from itertools import islice

import re

from sqlalchemy import Integer, and_, case, func, literal, or_, select
from sqlalchemy.dialects.postgresql import insert

from app.storage.postgres.models import chunks, entities, facts, relations


def upsert_rows(connection, table, rows, batch_size=1000):
    statement = insert(table)
    statement = statement.on_conflict_do_update(
        index_elements=list(table.primary_key.columns),
        set_={column.name: statement.excluded[column.name]
              for column in table.columns if not column.primary_key},
    )
    rows = iter(rows)
    while batch := list(islice(rows, batch_size)):
        connection.execute(statement, batch)


def get_counts(connection):
    return {
        table.name: connection.scalar(select(func.count()).select_from(table))
        for table in (entities, chunks, relations, facts)
    }


def chunk_batches(connection, batch_size=64, limit=None):
    statement = select(chunks).order_by(chunks.c.chunk_id)
    if limit is not None:
        statement = statement.limit(limit)
    result = connection.execute(statement.execution_options(yield_per=batch_size)).mappings()
    while batch := list(islice(result, batch_size)):
        yield [dict(row) for row in batch]


def get_chunks_by_ids(connection, chunk_ids):
    if not chunk_ids:
        return {}
    return {row["chunk_id"]: dict(row) for row in connection.execute(
        select(chunks).where(chunks.c.chunk_id.in_(chunk_ids))
    ).mappings()}


def find_query_names(connection, query, table_name=None):
    from app.rag.search_query import normalize

    name = func.lower(func.replace(entities.c.name, "’", "'"))
    statement = select(entities.c.name).distinct().where(func.strpos(literal(normalize(query)), name) > 0)
    if table_name:
        statement = statement.where(entities.c.table_name == table_name)
    # Chỉ đọc tên đang có trong database, không giữ một danh mục tên hardcode.
    return connection.execute(statement.order_by(entities.c.name)).scalars().all()


def find_alias_candidates(connection, query, table_name=None):
    from app.rag.entity_resolution import alias_tokens

    tokens = alias_tokens(query)
    if not tokens:
        return []
    name = func.lower(func.replace(entities.c.name, "’", "'"))
    statement = select(entities.c.name, entities.c.table_name).distinct().where(
        or_(*(name.contains(token, autoescape=True) for token in tokens)),
        func.coalesce(entities.c.metadata["record_role"].astext, "").not_in(("view", "detail")),
    )
    if table_name:
        statement = statement.where(entities.c.table_name == table_name)
    return [dict(row) for row in connection.execute(statement.order_by(
        entities.c.table_name, entities.c.name)).mappings()]


def get_planner_context(connection, query, table_name=None):
    from app.rag.search_query import parse_query

    allowed = connection.execute(select(entities.c.table_name).distinct().order_by(entities.c.table_name)).scalars().all()
    # Tên đầy đủ nêu trong câu đứng trước; alias token bỏ từ chung nên có thể không tìm ra chúng.
    full_names = parse_query(query, find_query_names(connection, query, table_name)).names
    role = func.coalesce(entities.c.metadata["record_role"].astext, "")
    named = [dict(row) for row in connection.execute(select(entities.c.name, entities.c.table_name).distinct().where(
        entities.c.name.in_(full_names), role.not_in(("view", "detail")),
        *([entities.c.table_name == table_name] if table_name else []),
    ).order_by(entities.c.table_name, entities.c.name)).mappings()] if full_names else []
    aliases = sorted(find_alias_candidates(connection, query, table_name),
                     key=lambda row: (row["table_name"] != "npcs", row["table_name"], row["name"]))
    candidates = list({(row["table_name"], row["name"]): row for row in [
        *sorted(named, key=lambda row: row["table_name"] != "npcs"), *aliases]}.values())[:20]
    if not candidates:
        return {"allowed_tables": allowed, "candidates": []}
    order = {(row["table_name"], row["name"]): index for index, row in enumerate(candidates)}
    statement = select(entities.c.name, entities.c.table_name, entities.c.entity_id).where(or_(*(
        and_(entities.c.name == row["name"], entities.c.table_name == row["table_name"]) for row in candidates
    )), role.not_in(("view", "detail")))
    rows = sorted((dict(row) for row in connection.execute(statement).mappings()),
                  key=lambda row: (order[(row["table_name"], row["name"])], row["entity_id"]))
    return {"allowed_tables": allowed, "candidates": rows[:20]}


def get_upgrade_variants(connection, names):
    if connection is None or not names:
        return []
    level = chunks.c.metadata["level"].astext
    infusion = func.coalesce(chunks.c.metadata["infusion"].astext, "")
    statement = select(level.label("level"), infusion.label("infusion")).distinct().join(entities, and_(
        chunks.c.table_name == entities.c.table_name, chunks.c.entity_id == entities.c.entity_id,
    )).where(entities.c.name.in_(names), level.like("+%"))
    return [dict(row) for row in connection.execute(statement.order_by(level, infusion)).mappings()]


def find_named_chunks(connection, names, query, limit, table_name=None, level=None, infusion=None):
    from app.rag.search_query import normalize
    from app.rag.entity_resolution import is_service_query

    statement = select(chunks, facts.c.data.label("facts")).join(entities, and_(
        chunks.c.table_name == entities.c.table_name, chunks.c.entity_id == entities.c.entity_id,
    )).outerjoin(facts, and_(
        chunks.c.table_name == facts.c.table_name, chunks.c.entity_id == facts.c.entity_id,
    )).where(entities.c.name.in_(names))
    if table_name:
        statement = statement.where(chunks.c.table_name == table_name)
    if level is not None:
        statement = statement.where(chunks.c.metadata["level"].astext == level)
    if infusion is not None:
        statement = statement.where(func.lower(chunks.c.metadata["infusion"].astext) == infusion.lower())
    if level is None and infusion is None:
        # Không để hàng nghìn biến thể nâng cấp lấn át thông tin gốc khi tra tên/lore.
        statement = statement.where(func.coalesce(chunks.c.metadata["level"].astext, "") == "")
    query_text = normalize(query)
    lore = any(word in query_text for word in ("lore", "cốt truyện", "description", "mô tả"))
    stats = level is not None or infusion is not None or re.search(
        r"\b(?:stats?|hp|poise|damage|scaling|absorption|resistance|defen[cs]e|sát thương|máu|kháng|thông số)\b",
        query_text)
    # Câu hỏi chung cần thông tin vai trò/dịch vụ trước các hàng chỉ số NG lặp lại.
    if is_service_query(query) and level is None and infusion is None:
        sections = ("general_information", "facts", "description", "dialogue", "lore", "notes", "stats")
    elif lore:
        sections = ("lore", "description", "stats")
    elif stats:
        sections = ("stats", "upgrade", "description", "lore")
    else:
        sections = ("general_information", "description", "facts", "lore", "dialogue", "notes", "location", "stats")
    priority = case(*[(chunks.c.section == section, index) for index, section in enumerate(sections)], else_=10)
    return [dict(row) for row in connection.execute(statement.order_by(
        priority, chunks.c.table_name, chunks.c.chunk_id,
    ).limit(limit)).mappings()]


def find_teaching_chunks(connection, topic, limit):
    text = func.lower(chunks.c.text)
    sections = ("general_information", "facts", "description")
    priority = case(*[(chunks.c.section == section, index) for index, section in enumerate(sections)], else_=10)
    statement = select(chunks).where(
        chunks.c.table_name == "npcs", chunks.c.section.in_(sections),
        text.contains(topic.stem, autoescape=True),
        or_(*(text.contains(role, autoescape=True) for role in ("train", "teach", "merchant", "sells"))),
    ).order_by(priority, chunks.c.metadata["entity_name"].astext, chunks.c.chunk_id).limit(limit)
    return [dict(row) for row in connection.execute(statement).mappings()]


def find_phrase_chunks(connection, phrase, following, limit, table_name=None):
    # Tìm đoạn nhắc đúng cụm tên, loại chỗ cụm đó là phần đầu của tên dài hơn (… Fragment).
    def escape(value):
        return re.sub(r"([^\w\s])", r"\\\1", value)

    pattern = r"\m" + r"\s+".join(map(escape, phrase.split())) + r"\M"
    if following:
        pattern += r"(?!\s+(?:" + "|".join(map(escape, following)) + r")\M)"
    sections = ("location", "item_drops", "effect", "general_information", "description", "lore", "notes",
                "walkthrough", "dialogue")
    priority = case(*[(chunks.c.section == section, index) for index, section in enumerate(sections)], else_=10)
    statement = select(chunks).where(chunks.c.text.op("~*")(pattern),
                                     func.coalesce(chunks.c.metadata["level"].astext, "") == "")
    if table_name:
        statement = statement.where(chunks.c.table_name == table_name)
    return [dict(row) for row in connection.execute(statement.order_by(
        priority, chunks.c.metadata["entity_name"].astext, chunks.c.chunk_id).limit(limit)).mappings()]


def page(connection, statement, limit, offset):
    total = connection.scalar(select(func.count()).select_from(statement.order_by(None).subquery()))
    items = connection.execute(statement.limit(limit).offset(offset)).mappings().all()
    return {"items": [dict(row) for row in items], "total": total, "limit": limit, "offset": offset}


def search_entities(connection, name, table_name, limit, offset):
    lower_name = func.lower(entities.c.name)
    statement = select(
        entities.c.table_name, entities.c.entity_id, entities.c.name,
        entities.c.metadata["source_url"].astext.label("source_url"),
        entities.c.metadata["record_role"].astext.label("record_role"),
    ).where(lower_name.contains(name.lower(), autoescape=True))
    if table_name:
        statement = statement.where(entities.c.table_name == table_name)
    statement = statement.order_by(
        (lower_name == name.lower()).desc(), lower_name, entities.c.table_name, entities.c.entity_id,
    )
    return page(connection, statement, limit, offset)


def get_entity_details(connection, table_name, entity_id, chunks_limit, chunks_offset,
                       relations_limit, relations_offset):
    entity_key = and_(entities.c.table_name == table_name, entities.c.entity_id == entity_id)
    entity = connection.execute(select(entities).where(entity_key)).mappings().first()
    if entity is None:
        return None

    fact = connection.scalar(select(facts.c.data).where(
        facts.c.table_name == table_name, facts.c.entity_id == entity_id,
    ))
    # Giữ thứ tự các phần văn bản của cùng một bản ghi nguồn.
    chunk_order = [func.coalesce(func.nullif(chunks.c.metadata[field].astext, "").cast(Integer), 0)
                   for field in ("unit_index", "unit_part", "chunk_index")]
    chunk_query = select(chunks).where(
        chunks.c.table_name == table_name, chunks.c.entity_id == entity_id,
    ).order_by(*chunk_order, chunks.c.chunk_id)

    source, target = entities.alias("source"), entities.alias("target")
    relation_query = select(
        relations, source.c.name.label("from_name"), target.c.name.label("to_name"),
    ).join(source, and_(relations.c.from_table == source.c.table_name,
                       relations.c.from_entity_id == source.c.entity_id)).join(
        target, and_(relations.c.to_table == target.c.table_name,
                     relations.c.to_entity_id == target.c.entity_id),
    ).where(or_(
        and_(relations.c.from_table == table_name, relations.c.from_entity_id == entity_id),
        and_(relations.c.to_table == table_name, relations.c.to_entity_id == entity_id),
    )).order_by(relations.c.relation, relations.c.relation_id)

    return {
        "entity": dict(entity), "facts": fact,
        "chunks": page(connection, chunk_query, chunks_limit, chunks_offset),
        "relations": page(connection, relation_query, relations_limit, relations_offset),
    }
