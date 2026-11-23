import logging

from sqlalchemy import func, select, text

from app.config import settings
from app.rag.embeddings import encode
from app.storage.postgres.connection import get_engine
from app.storage.postgres.models import chunks
from app.storage.postgres.repositories import chunk_batches
from app.storage.qdrant.client import get_client
from app.storage.qdrant.collections import ensure_collection
from app.storage.qdrant.vector_store import pending_chunks, upsert_vectors

logger = logging.getLogger(__name__)


def index_vectors(limit=None):
    if limit is not None and limit < 1:
        raise ValueError("Limit must be positive")
    client = get_client()
    ensure_collection(client, create=True)
    engine = get_engine()
    processed = indexed = skipped = 0
    try:
        # Snapshot chỉ đọc: không sửa dữ liệu PostgreSQL trong lúc index.
        with engine.connect().execution_options(isolation_level="REPEATABLE READ") as connection:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            total = connection.scalar(select(func.count()).select_from(chunks))
            for rows in chunk_batches(connection, limit=limit):
                pending = pending_chunks(client, rows)
                if pending:
                    vectors = encode([row["text"] for row in pending], allow_download=True)
                    upsert_vectors(client, pending, vectors)
                processed += len(rows)
                indexed += len(pending)
                skipped += len(rows) - len(pending)
                if processed % 1024 == 0 or processed == min(limit or total, total):
                    logger.info("Chunks %s/%s; indexed=%s skipped=%s", processed, min(limit or total, total), indexed, skipped)
        count = client.count(settings.qdrant_collection, exact=True).count
        if limit is None and count != total:
            raise ValueError("Vector count differs from PostgreSQL; collection may contain old chunks")
        return {"collection": settings.qdrant_collection, "total_chunks": total,
                "processed": processed, "indexed": indexed, "skipped": skipped,
                "vector_count": count, "complete": processed == total and count == total}
    finally:
        engine.dispose()
