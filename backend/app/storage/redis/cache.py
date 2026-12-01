"""Bounded, optional Redis text cache; callers decide what is safe to cache."""
from redis import Redis
from redis.backoff import NoBackoff
from redis.retry import Retry

from app.config import settings


def _client() -> Redis:
    return Redis.from_url(settings.redis_url, decode_responses=True,
                          socket_connect_timeout=0.2, socket_timeout=0.2,
                          retry=Retry(NoBackoff(), 0))


def read(key: str) -> str | None:
    with _client() as client:
        return client.get(key)


def write(key: str, value: str, ttl: int) -> None:
    with _client() as client:
        client.set(key, value, ex=ttl)
