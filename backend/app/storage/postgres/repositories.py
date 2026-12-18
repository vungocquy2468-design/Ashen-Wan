from itertools import islice, pairwise

import re

from sqlalchemy import Integer, Numeric, Text, and_, case, cast, func, literal, literal_column, or_, select, tuple_
from sqlalchemy.dialects.postgresql import TSQUERY, distinct_on, insert
from sqlalchemy.engine import Connection

from app.storage.postgres.models import chunks, entities, facts, relations
from app.text import contains_name, normalize

# ~22.000 dòng nâng cấp (+0…+15 mỗi infusion) gần như trùng chữ; tìm kiếm chung loại chúng ra.
UPGRADE_TABLES = ("weapons_upgrades", "shields_upgrades")
# Phải viết đúng như biểu thức của index ix_chunks_text_fts thì PostgreSQL mới dùng index.
FTS_CONFIG = literal_column("'english'")
MAIN_ROLE = func.coalesce(entities.c.metadata["record_role"].astext, "").not_in(("view", "detail"))
SECTION_GROUP = func.split_part(chunks.c.section, " > ", 1)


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


def search_documents(connection):
    """Index original text only, keeping upgrade variants in their dedicated tool."""
    statement = select(chunks.c.chunk_id, chunks.c.table_name, chunks.c.metadata["entity_name"].astext,
                       chunks.c.section, chunks.c.text).where(
        chunks.c.table_name.not_in(UPGRADE_TABLES), chunks.c.source_url != "",
        chunks.c.metadata["entity_name"].astext.is_not(None))
    yield from connection.execute(statement)


def find_query_names(connection, query, table_name=None):
    name = func.lower(func.replace(entities.c.name, "’", "'"))
    statement = select(entities.c.name).distinct().where(func.strpos(literal(normalize(query)), name) > 0)
    if table_name:
        statement = statement.where(entities.c.table_name == table_name)
    # Chỉ đọc tên đang có trong database, không giữ một danh mục tên hardcode.
    return connection.execute(statement.order_by(entities.c.name)).scalars().all()


def _swapped_letters(name: str, text: str) -> bool:
    # pg_trgm có thể xếp tên ngắn hơn lên trước khi hai chữ liền nhau bị đảo.
    for i, (a, b) in enumerate(zip(name, name[1:])):
        if a != b and a.isalpha() and b.isalpha() and contains_name(text, name[:i] + b + a + name[i+2:]):
            return True
    return False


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
    rows = connection.execute(statement.group_by(entities.c.name).order_by(score.desc())).all()
    swapped = [row.name for row in rows if _swapped_letters(normalize(row.name), text)]
    if swapped:
        return swapped[0] if len(swapped) == 1 else None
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


def find_bosses_dropping(connection, soul: str) -> list[str]:
    """Chỉ nối công thức với boss khi tên linh hồn khớp nguyên cụm trong vật phẩm rơi."""
    if not soul:
        return []
    statement = select(facts.c.data["name"].astext, facts.c.data["item_drops"].astext).where(
        facts.c.table_name == "bosses").order_by(facts.c.entity_id)
    return [name for name, drops in connection.execute(statement)
            if name and drops and contains_name(normalize(drops), normalize(soul))]


def get_facts(connection, keys):
    """Dòng facts theo danh sách (table_name, entity_id), giữ thứ tự của keys; bỏ khóa không có facts."""
    keys = list(dict.fromkeys(keys))
    if not keys:
        return []
    statement = select(facts).where(tuple_(facts.c.table_name, facts.c.entity_id).in_(keys))
    found = {(row["table_name"], row["entity_id"]): dict(row) for row in connection.execute(statement).mappings()}
    return [found[key] for key in keys if key in found]


def search_entity_names(connection, name, table_name=None, limit=5, min_score=0.5):
    """Thực thể có tên gần `name` nhất: khớp đúng trước, rồi theo word_similarity của pg_trgm.

    'Cornyx' -> 'Cornyx of the Great Swamp', 'Claymor' -> 'Claymore'. Bỏ hàng phụ view/detail và bảng
    nâng cấp (cùng tên với vũ khí gốc). Trả {name, table_name, score}, score 2 là khớp đúng.
    """
    text = normalize(name)
    lowered = func.lower(func.replace(entities.c.name, "’", "'"))
    similarity = func.word_similarity(text, lowered)
    score = func.max(func.greatest(case((lowered == text, 2.0), else_=0.0), similarity)).label("score")
    statement = select(entities.c.name, entities.c.table_name, score).where(
        similarity >= min_score, entities.c.table_name.not_in(UPGRADE_TABLES), MAIN_ROLE)
    if table_name:
        statement = statement.where(entities.c.table_name == table_name)
    # Hòa điểm: thực thể có nhiều chunk (thường là đối tượng chính, như NPC) trước món phụ cùng tên.
    statement = statement.group_by(entities.c.name, entities.c.table_name).order_by(
        score.desc(), func.max(entities.c.chunk_count).desc(), entities.c.name).limit(limit)
    return [{**row, "score": round(float(row["score"]), 2)} for row in connection.execute(statement).mappings()]


def search_chunks_text(connection, query, limit, table_name=None, exclude_tables=()):
    """Tìm từ khóa bằng full-text PostgreSQL trên chunks.text (kèm facts).

    Ưu tiên đúng cụm từ, đủ mọi từ, rồi cụm hai từ. Giữ thứ tự cũ cho các từ đơn
    để không làm mất ngữ cảnh của tên riêng trong câu có nhiều từ ngoài từ điển.
    """
    all_terms = func.plainto_tsquery(FTS_CONFIG, query)
    tsquery = cast(func.replace(all_terms.cast(Text), "&", "|"), TSQUERY)
    document = func.to_tsvector(FTS_CONFIG, chunks.c.text)
    phrase = document.op("@@")(func.phraseto_tsquery(FTS_CONFIG, query))  # các từ đứng liền nhau
    complete = document.op("@@")(all_terms)
    rank = func.ts_rank_cd(document, tsquery).label("rank")
    order = [phrase.desc(), complete.desc()]
    words = query.split()
    if 2 < len(words) <= 12:
        # Loại cụm chỉ còn một từ sau khi PostgreSQL bỏ stopword (ví dụ "to farm").
        pairs = [func.phraseto_tsquery(FTS_CONFIG, f"{a} {b}") for a, b in pairwise(words)]
        adjacent = or_(*(and_(func.numnode(pair) > 1, document.op("@@")(pair)) for pair in pairs))
        order.append(adjacent.desc())
    statement = select(chunks, facts.c.data.label("facts"), rank, complete.label("all_terms")).outerjoin(facts, and_(
        chunks.c.table_name == facts.c.table_name, chunks.c.entity_id == facts.c.entity_id,
    )).where(document.op("@@")(tsquery))
    if table_name:
        statement = statement.where(chunks.c.table_name == table_name)
    if exclude_tables:
        statement = statement.where(chunks.c.table_name.not_in(exclude_tables))
    return [dict(row) for row in connection.execute(
        statement.order_by(*order, rank.desc(), chunks.c.chunk_id).limit(limit)).mappings()]


def find_search_overviews(connection, names: list[str], sections: tuple[str, ...],
                          table_name: str | None = None) -> list[dict]:
    """One original passage per title, table and section, excluding upgrade variants."""
    if not names:
        return []
    key = (entities.c.name, chunks.c.table_name, chunks.c.section)
    statement = select(chunks, facts.c.data.label("facts")).join(entities, and_(
        chunks.c.table_name == entities.c.table_name, chunks.c.entity_id == entities.c.entity_id,
    )).outerjoin(facts, and_(
        chunks.c.table_name == facts.c.table_name, chunks.c.entity_id == facts.c.entity_id,
    )).where(func.lower(entities.c.name).in_([name.lower() for name in names]),
             chunks.c.table_name.not_in(UPGRADE_TABLES), chunks.c.section.in_(sections),
             chunks.c.source_url != "")
    if table_name:
        statement = statement.where(chunks.c.table_name == table_name)
    # Stable first part of each passage, even if the same title has multiple views.
    order = [func.coalesce(func.nullif(chunks.c.metadata[field].astext, "").cast(Integer), 0)
             for field in ("unit_index", "unit_part", "chunk_index")]
    statement = statement.ext(distinct_on(*key)).order_by(*key, MAIN_ROLE.desc(), *order, chunks.c.chunk_id)
    return [dict(row) for row in connection.execute(statement).mappings()]


def find_base_stats(connection, table_name: str, entity_id: str) -> list[dict]:
    """Một dòng NG đầu cho đúng đối tượng cha. Giữ tên biến thể trong văn bản nguồn."""
    variant = chunks.c.metadata["variant"].astext
    statement = select(chunks, facts.c.data.label("facts")).join(entities, and_(
        chunks.c.table_name == entities.c.table_name, chunks.c.entity_id == entities.c.entity_id,
    )).outerjoin(facts, and_(
        chunks.c.table_name == facts.c.table_name, chunks.c.entity_id == facts.c.entity_id,
    )).where(entities.c.parent_table == table_name, entities.c.parent_entity_id == entity_id,
             chunks.c.table_name == f"{table_name}_stats", chunks.c.section == "stats",
             chunks.c.metadata["ng"].astext == "0").order_by(
        case((variant.in_(("Main", "Default")), 0), else_=1), variant, chunks.c.chunk_id)
    return [dict(row) for row in connection.execute(statement.limit(1)).mappings()]


def find_entity_chunks(connection, name, table_name=None, section_groups=(), limit=5):
    """Chunk thông tin gốc (không gồm dòng nâng cấp) của thực thể có đúng tên `name`, kèm facts.

    section_groups lọc theo nhóm section cấp đầu ('dialogue' gồm cả 'dialogue > When first met').
    Nhiều nhóm: lấy lần lượt một chunk mỗi nhóm trước khi lấy chunk thứ hai, vẫn giữ limit.
    Không hoặc một nhóm: xoay vòng theo bảng (bosses rồi bosses_stats...) theo cùng cách.
    """
    statement = select(chunks, facts.c.data.label("facts")).join(entities, and_(
        chunks.c.table_name == entities.c.table_name, chunks.c.entity_id == entities.c.entity_id,
    )).outerjoin(facts, and_(
        chunks.c.table_name == facts.c.table_name, chunks.c.entity_id == facts.c.entity_id,
    )).where(func.lower(entities.c.name) == name.strip().lower(), chunks.c.table_name.not_in(UPGRADE_TABLES))
    if table_name:
        statement = statement.where(chunks.c.table_name == table_name)
    groups = tuple(dict.fromkeys(section_groups))
    if groups:
        statement = statement.where(SECTION_GROUP.in_(groups))
    # ng/variant: dòng chỉ số boss/enemy/NPC đều có unit_index 0; không sắp thì NG0 có thể bị limit cắt.
    chunk_order = [func.coalesce(func.nullif(chunks.c.metadata[field].astext, "").cast(Integer), 0)
                   for field in ("unit_index", "unit_part", "chunk_index", "ng")]
    order = (chunks.c.table_name, *chunk_order, func.coalesce(chunks.c.metadata["variant"].astext, ""),
             chunks.c.chunk_id)
    # Một nhóm có thể chiếm hết limit (dialogue; hay 11 section của bosses che bosses_stats chứa souls/HP),
    # nên xếp hạng trong từng nhóm trước khi cắt. Nhiều section: nhóm theo section, còn lại theo bảng.
    by_section = len(groups) > 1
    group = SECTION_GROUP if by_section else chunks.c.table_name
    ranked = statement.add_columns(group.label("rank_group"), func.row_number().over(
        partition_by=group, order_by=order).label("section_rank")).subquery()
    priority = (case({group: index for index, group in enumerate(groups)}, value=ranked.c.rank_group)
                if by_section else ranked.c.rank_group)
    statement = select(*(ranked.c[column.key] for column in chunks.c), ranked.c.facts).order_by(
        ranked.c.section_rank, priority, ranked.c.chunk_id)
    return [dict(row) for row in connection.execute(statement.limit(limit)).mappings()]


def find_variant_chunks(connection, name, level=None, infusion=None, limit=6):
    """Dòng nâng cấp (vũ khí/khiên) theo tên, lọc cấp và/hoặc infusion nếu có, kèm facts."""
    level_value = chunks.c.metadata["level"].astext
    infusion_value = func.coalesce(chunks.c.metadata["infusion"].astext, "")
    statement = select(chunks, facts.c.data.label("facts")).join(entities, and_(
        chunks.c.table_name == entities.c.table_name, chunks.c.entity_id == entities.c.entity_id,
    )).outerjoin(facts, and_(
        chunks.c.table_name == facts.c.table_name, chunks.c.entity_id == facts.c.entity_id,
    )).where(func.lower(entities.c.name) == name.strip().lower(), chunks.c.table_name.in_(UPGRADE_TABLES),
             level_value.like("+%"))
    if level is not None:
        statement = statement.where(level_value == level)
    if infusion is not None:
        statement = statement.where(func.lower(infusion_value) == infusion.strip().lower())
    level_number = func.nullif(func.ltrim(level_value, "+"), "").cast(Integer)
    return [dict(row) for row in connection.execute(statement.order_by(
        infusion_value, level_number, chunks.c.chunk_id).limit(limit)).mappings()]


def list_section_groups(connection, min_chunks=20):
    """Nhóm section cấp đầu có ít nhất `min_chunks` chunk, nhiều trước; đọc từ dữ liệu, không hardcode."""
    count = func.count().label("count")
    statement = select(SECTION_GROUP.label("section"), count).group_by(SECTION_GROUP).having(
        count >= min_chunks).order_by(count.desc(), SECTION_GROUP)
    return list(connection.execute(statement).scalars())


def list_entity_tables(connection):
    """Các bảng (loại đối tượng) đang có trong database."""
    return list(connection.execute(select(entities.c.table_name).distinct().order_by(entities.c.table_name)).scalars())


def evidence_tables(connection: Connection) -> tuple[tuple[str, ...], dict[str, str]]:
    """A view can be redirected only if all its rows share a searchable canonical table."""
    statement = select(entities.c.table_name, entities.c.canonical_table,
                       func.max(entities.c.chunk_count)).group_by(entities.c.table_name, entities.c.canonical_table)
    targets: dict[str, set[str | None]] = {}
    searchable = set()
    for table, canonical, count in connection.execute(statement):
        targets.setdefault(table, set()).add(canonical)
        if count:
            searchable.add(table)
    aliases = {table: target for table, names in targets.items() if table not in searchable and len(names) == 1
               for target in names if target in searchable}
    return tuple(sorted(searchable)), aliases


def find_related_entities(connection, name, limit, exclude=()):
    """Quan hệ của thực thể (theo tên, cả hai chiều), bỏ các loại trong `exclude`, ví dụ requires_input.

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
            relations.c.relation.not_in(exclude))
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
