import httpx

from app.config import settings


async def check_connection() -> None:
    async with httpx.AsyncClient(timeout=3, trust_env=False) as client:
        response = await client.get(f"{settings.qdrant_url.rstrip('/')}/readyz")
        response.raise_for_status()
