from pathlib import Path

from sqlalchemy import func, select, text

from app.ingest.readers import file_hash, read_csv, validate_dataset
from app.storage.postgres.connection import get_engine
from app.storage.postgres.models import chunks, entities, facts, relations
from app.storage.postgres.repositories import get_counts, upsert_rows


def entity_rows(path):
    for row in read_csv(path):
        yield {
            "table_name": row["table_name"], "entity_id": row["entity_id"],
            "name": row["entity_name"], "chunk_count": int(row["chunk_count"]),
            "parent_table": row["parent_table"] or None,
            "parent_entity_id": row["parent_entity_id"] or None,
            "canonical_table": row["canonical_table"] or None,
            "canonical_entity_id": row["canonical_entity_id"] or None,
            "metadata": row,
        }


def chunk_rows(path):
    fields = ("chunk_id", "table_name", "entity_id", "section", "context_group_id", "text", "source_url")
    for row in read_csv(path):
        yield {**{field: row[field] for field in fields},
               "token_count": int(row["token_count"]), "metadata": row}


def relation_rows(path):
    fields = ("relation_id", "from_table", "from_entity_id", "relation", "to_table", "to_entity_id", "group_id")
    for row in read_csv(path):
        yield {**{field: row[field] for field in fields}, "metadata": row}


def ingest(directory, validate_only=False):
    directory = Path(directory).resolve()
    source = validate_dataset(directory)
    if validate_only:
        return source["counts"]

    engine = get_engine()
    try:
        # Một transaction: có lỗi thì rollback toàn bộ; chạy lại cập nhật theo ID.
        with engine.begin() as connection:
            upsert_rows(connection, entities, entity_rows(directory / "rag_entities.csv"))
            for path in source["category_files"]:
                rows = ({"table_name": path.stem, "entity_id": row["entity_id"], "data": row}
                        for row in read_csv(path))
                upsert_rows(connection, facts, rows)
            upsert_rows(connection, chunks, chunk_rows(directory / "rag_chunks.csv"))
            upsert_rows(connection, relations, relation_rows(directory / "rag_relations.csv"))
            connection.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))

            counts = get_counts(connection)
            by_table = dict(connection.execute(
                select(facts.c.table_name, func.count()).group_by(facts.c.table_name)
            ).all())
            if counts != source["counts"] or by_table != dict(source["facts_by_table"]):
                raise ValueError("Database row counts differ from the input snapshot")
            if any(file_hash(path) != digest for path, digest in source["hashes"].items()):
                raise ValueError("Input changed during ingestion; transaction rolled back")
        return counts
    finally:
        engine.dispose()
