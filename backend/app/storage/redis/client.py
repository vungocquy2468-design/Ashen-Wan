from redis.asyncio import Redis

from app.config import settings


async def check_connection() -> None:
    async with Redis.from_url(
        settings.redis_url,
        socket_connect_timeout=3,
        socket_timeout=3,
    ) as client:
        await client.ping()
