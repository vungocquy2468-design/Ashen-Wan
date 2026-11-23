from qdrant_client import models

from app.config import settings
from app.rag.embeddings import embedding_config


class VectorStoreError(RuntimeError):
    pass


def ensure_collection(client, *, create=False):
    name = settings.qdrant_collection
    if not client.collection_exists(name):
        if not create:
            raise VectorStoreError("Vector collection is missing; run indexing first")
        client.create_collection(
            name,
            vectors_config=models.VectorParams(size=settings.embedding_dimensions, distance=models.Distance.COSINE),
            metadata={"embedding": embedding_config()},
        )
    info = client.get_collection(name)
    vector = info.config.params.vectors
    if (not isinstance(vector, models.VectorParams)
            or vector.size != settings.embedding_dimensions
            or vector.distance != models.Distance.COSINE
            or (info.config.metadata or {}).get("embedding") != embedding_config()):
        raise VectorStoreError("Collection uses a different embedding configuration; choose another collection name")
    return info
