from functools import lru_cache

import httpx
from qdrant_client import QdrantClient

from app.config import settings


@lru_cache(maxsize=1)
def get_client():
    return QdrantClient(url=settings.qdrant_url, timeout=15)


def close_client():
    if get_client.cache_info().currsize:
        get_client().close()
        get_client.cache_clear()


async def check_connection() -> None:
    async with httpx.AsyncClient(timeout=3, trust_env=False) as client:
        response = await client.get(f"{settings.qdrant_url.rstrip('/')}/readyz")
        response.raise_for_status()
