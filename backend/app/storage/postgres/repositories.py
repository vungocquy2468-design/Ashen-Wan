from itertools import islice

import re

from sqlalchemy import Integer, Numeric, and_, case, func, literal, or_, select, tuple_
from sqlalchemy.dialects.postgresql import insert

from app.storage.postgres.models import chunks, entities, facts, relations
from app.text import normalize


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
    name = func.lower(func.replace(entities.c.name, "’", "'"))
    statement = select(entities.c.name).distinct().where(func.strpos(literal(normalize(query)), name) > 0)
    if table_name:
        statement = statement.where(entities.c.table_name == table_name)
    # Chỉ đọc tên đang có trong database, không giữ một danh mục tên hardcode.
    return connection.execute(statement.order_by(entities.c.name)).scalars().all()


def find_similar_name(connection, query, table_name=None, min_score=0.65):
    """Tên thực thể gần đúng nhất với câu gõ sai chính tả, ví dụ 'Claymor' -> 'Claymore'.

    Dùng strict_word_similarity của pg_trgm: so tên với đoạn khớp nhất trong câu.
    Trả None khi không đủ giống hoặc hai tên hòa điểm, để không đoán bừa.
    """
    text = normalize(query)
    name = func.lower(func.replace(entities.c.name, "’", "'"))
    score = func.max(func.strict_word_similarity(name, text)).label("score")
    statement = select(entities.c.name, score).where(
        name.op("<%")(text),  # Lọc sơ bộ: word_similarity >= 0,6 (ngưỡng mặc định của pg_trgm).
        func.strpos(text, name) == 0,  # Tên đã có nguyên văn trong câu thì không cần khớp mờ.
        func.length(name) >= 6,  # Tên quá ngắn dễ khớp nhầm.
        func.coalesce(entities.c.metadata["record_role"].astext, "").not_in(("view", "detail")),
    )
    if table_name:
        statement = statement.where(entities.c.table_name == table_name)
    rows = connection.execute(statement.group_by(entities.c.name).order_by(score.desc()).limit(2)).all()
    if not rows or rows[0].score < min_score or (len(rows) > 1 and rows[1].score == rows[0].score):
        return None
    return rows[0].name


def find_alias_candidates(connection, tokens, table_name=None):
    """Thực thể có tên chứa một trong các token (từ alias_tokens() ở tầng RAG)."""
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


def get_upgrade_variants(connection, names):
    if connection is None or not names:
        return []
    level = chunks.c.metadata["level"].astext
    infusion = func.coalesce(chunks.c.metadata["infusion"].astext, "")
    statement = select(level.label("level"), infusion.label("infusion")).distinct().join(entities, and_(
        chunks.c.table_name == entities.c.table_name, chunks.c.entity_id == entities.c.entity_id,
    )).where(entities.c.name.in_(names), level.like("+%"))
    return [dict(row) for row in connection.execute(statement.order_by(level, infusion)).mappings()]


def find_named_chunks(connection, names, sections, limit, table_name=None, level=None, infusion=None):
    """Chunk của các thực thể theo tên, ưu tiên theo thứ tự `sections`.

    Tầng RAG quyết định thứ tự section từ ý định câu hỏi (query_intent.section_priority);
    hàm này chỉ chạy SQL.
    """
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
    priority = case(*[(chunks.c.section == section, index) for index, section in enumerate(sections)], else_=10)
    return [dict(row) for row in connection.execute(statement.order_by(
        priority, chunks.c.table_name, chunks.c.chunk_id,
    ).limit(limit)).mappings()]


def get_facts(connection, keys):
    """Dòng facts theo danh sách (table_name, entity_id), giữ thứ tự của keys; bỏ khóa không có facts."""
    keys = list(dict.fromkeys(keys))
    if not keys:
        return []
    statement = select(facts).where(tuple_(facts.c.table_name, facts.c.entity_id).in_(keys))
    found = {(row["table_name"], row["entity_id"]): dict(row) for row in connection.execute(statement).mappings()}
    return [found[key] for key in keys if key in found]


def find_related_entities(connection, name, kinds, limit):
    """Quan hệ của thực thể (theo tên, cả hai chiều) thuộc các loại `kinds`, ví dụ requires_input.

    Trả {relation, from_name, from_table, to_name, to_table}; bên gọi tự chọn phía đối diện.
    """
    source, target = entities.alias("source"), entities.alias("target")
    lowered = name.strip().lower()
    statement = select(
        relations.c.relation, source.c.name.label("from_name"), source.c.table_name.label("from_table"),
        target.c.name.label("to_name"), target.c.table_name.label("to_table"),
    ).distinct().join(source, and_(relations.c.from_table == source.c.table_name,
                                   relations.c.from_entity_id == source.c.entity_id)).join(
        target, and_(relations.c.to_table == target.c.table_name, relations.c.to_entity_id == target.c.entity_id),
    ).where(or_(func.lower(source.c.name) == lowered, func.lower(target.c.name) == lowered),
            relations.c.relation.in_(kinds))
    return [dict(row) for row in connection.execute(statement.order_by(
        relations.c.relation, target.c.name, source.c.name).limit(limit)).mappings()]


def find_entity_tables(connection, name, table_name=None):
    """Các bảng có thực thể mang đúng tên này (không phân biệt hoa thường)."""
    statement = select(entities.c.name, entities.c.table_name).distinct().where(
        func.lower(entities.c.name) == name.strip().lower())
    if table_name:
        statement = statement.where(entities.c.table_name == table_name)
    return [dict(row) for row in connection.execute(statement.order_by(entities.c.table_name)).mappings()]


def rank_upgrade_facts(connection, table_name, stat, level, infusion, limit):
    """Xếp các biến thể nâng cấp theo một chỉ số số học, cao xuống thấp.

    Ví dụ: vũ khí Heavy +10 có physical_damage cao nhất. Bỏ giá trị không phải số ('-', '?').
    `stat` phải được bên gọi kiểm tra trong danh sách cho phép trước khi truyền vào.
    """
    value = facts.c.data[stat].astext
    statement = select(chunks, facts.c.data.label("facts")).join(facts, and_(
        chunks.c.table_name == facts.c.table_name, chunks.c.entity_id == facts.c.entity_id,
    )).where(
        chunks.c.table_name == table_name,
        facts.c.data["level"].astext == level,
        func.lower(facts.c.data["infusion"].astext) == infusion.lower(),
        value.op("~")(r"^[0-9]+(\.[0-9]+)?$"),
    ).order_by(value.cast(Numeric).desc(), chunks.c.chunk_id).limit(limit)
    return [dict(row) for row in connection.execute(statement).mappings()]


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
