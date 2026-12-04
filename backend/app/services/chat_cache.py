"""Cache only checked chat responses; context and deployment changes partition keys."""
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
from threading import Lock
from weakref import WeakValueDictionary

from redis.exceptions import RedisError

from app.api.schemas.chat import ChatResponse
from app.config import settings
from app.storage.redis import cache as store
from app.telemetry import current_metrics, event, measure

MAX_CACHE_BYTES = 1_000_000
_locks: WeakValueDictionary[str, Lock] = WeakValueDictionary()
_guard = Lock()


@contextmanager
def _key_lock(key: str) -> Iterator[None]:
    # Coalesce identical misses in this single-worker deployment, without retaining every key.
    with _guard:
        if (lock := _locks.get(key)) is None:
            lock = Lock()
            _locks[key] = lock
    with measure("cache_wait"):
        lock.acquire()
    try:
        yield
    finally:
        lock.release()


@cache
def source_revision() -> str:
    root = Path(__file__).resolve().parents[1]
    digest = sha256()
    for path in sorted(root.rglob("*")):
        if path.suffix in {".py", ".md"}:
            digest.update(path.relative_to(root).as_posix().encode())
            digest.update(path.read_bytes())
    return digest.hexdigest()


def cache_key(query: str, history: Sequence[Mapping[str, str]], table_name: str | None, limit: int) -> str:
    config = settings.model_dump(exclude={"openai_api_key", "postgres_password", "redis_url", "api_public_url"})
    payload = {"query": query, "history": list(history), "table_name": table_name, "limit": limit,
               "config": config, "source_revision": source_revision()}
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return "ashen:chat:v1:" + sha256(encoded.encode()).hexdigest()


def cacheable(answer: ChatResponse) -> bool:
    return (not answer.insufficient_evidence and not answer.unverified and not answer.needs_clarification
            and not answer.warnings and bool(answer.sources)
            and all(source.text.strip() and source.text_vi.strip() for source in answer.sources))


def answer_cached(generate: Callable[[], ChatResponse], query: str, history: Sequence[Mapping[str, str]],
                  table_name: str | None, limit: int, *, use_cache: bool) -> ChatResponse:
    metrics = current_metrics()
    if not settings.chat_cache_enabled or not use_cache:
        if metrics:
            metrics.cache = "disabled" if not settings.chat_cache_enabled else "bypass"
        return generate()
    key = cache_key(query, history, table_name, limit)
    with _key_lock(key):
        try:
            with measure("cache_read"):
                raw = store.read(key)
        except (RedisError, ValueError, OSError):
            if metrics:
                metrics.cache = "error"
            event("cache_unavailable", operation="read")
            return generate()
        if raw is not None and len(raw.encode()) <= MAX_CACHE_BYTES:
            try:
                answer = ChatResponse.model_validate_json(raw)
                if cacheable(answer):
                    if metrics:
                        metrics.cache = "hit"
                    return answer.model_copy(update={"requests": 0, "http_requests": 0,
                                                     "steps": [], "cache_hit": True})
            except ValueError:
                event("cache_invalid")
        if metrics:
            metrics.cache = "miss"
        answer = generate()
        if cacheable(answer):
            raw = answer.model_dump_json()
            if len(raw.encode()) <= MAX_CACHE_BYTES:
                try:
                    with measure("cache_write"):
                        store.write(key, raw, settings.chat_cache_ttl_seconds)
                except (RedisError, ValueError, OSError):
                    if metrics:
                        metrics.cache = "error"
                    event("cache_unavailable", operation="write")
        return answer
