import hashlib
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import models

from app.config import settings
from app.rag.embeddings import embedding_id


def point_id(chunk_id):
    return str(uuid5(NAMESPACE_URL, "ashen-wan:chunk:" + chunk_id))


def content_hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def pending_chunks(client, rows):
    existing = client.retrieve(
        settings.qdrant_collection, ids=[point_id(row["chunk_id"]) for row in rows],
        with_payload=True, with_vectors=False,
    )
    payloads = {str(point.id): point.payload or {} for point in existing}
    return [row for row in rows if (
        payloads.get(point_id(row["chunk_id"]), {}).get("content_hash") != content_hash(row["text"])
        or payloads.get(point_id(row["chunk_id"]), {}).get("embedding_id") != embedding_id()
    )]


def upsert_vectors(client, rows, vectors):
    if len(rows) != len(vectors):
        raise ValueError("Each chunk must have exactly one vector")
    points = [models.PointStruct(
        id=point_id(row["chunk_id"]), vector=vector,
        payload={**{key: row[key] for key in ("chunk_id", "table_name", "entity_id", "section", "source_url")},
                 "content_hash": content_hash(row["text"]), "embedding_id": embedding_id()},
    ) for row, vector in zip(rows, vectors)]
    if points:
        client.upsert(settings.qdrant_collection, points=points, wait=True)


def search_vectors(client, vector, limit, table_name=None, exclude_tables=()):
    conditions = [models.FieldCondition(key="embedding_id", match=models.MatchValue(value=embedding_id()))]
    if table_name:
        conditions.append(models.FieldCondition(key="table_name", match=models.MatchValue(value=table_name)))
    # Loại bảng ngay trong Qdrant để chúng không chiếm chỗ trong top `limit`.
    excluded = [models.FieldCondition(key="table_name", match=models.MatchAny(any=list(exclude_tables)))]
    return client.query_points(
        settings.qdrant_collection, query=vector, limit=limit,
        query_filter=models.Filter(must=conditions, must_not=excluded if exclude_tables else None),
        with_payload=True, with_vectors=False,
    ).points
