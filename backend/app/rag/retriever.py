from app.rag.embeddings import encode
from app.storage.postgres.repositories import get_chunks_by_ids
from app.storage.qdrant.collections import ensure_collection
from app.storage.qdrant.vector_store import content_hash, search_vectors


def retrieve(connection, client, query, limit=5, table_name=None):
    ensure_collection(client)
    vector = encode([query], query=True)[0]
    hits = search_vectors(client, vector, limit, table_name)
    rows = get_chunks_by_ids(connection, [hit.payload["chunk_id"] for hit in hits])
    items = []
    for hit in hits:
        row = rows.get(hit.payload["chunk_id"])
        # Bỏ vector cũ nếu văn bản PostgreSQL đã thay đổi hoặc bị xóa.
        if row is None or content_hash(row["text"]) != hit.payload.get("content_hash"):
            continue
        items.append({**{key: row[key] for key in ("chunk_id", "table_name", "entity_id", "section", "text", "source_url")},
                      "entity_name": row["metadata"].get("entity_name", ""), "score": hit.score})
    return {"items": items, "limit": limit}
