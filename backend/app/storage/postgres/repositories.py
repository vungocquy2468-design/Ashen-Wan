from itertools import islice

from sqlalchemy import Integer, and_, func, or_, select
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
