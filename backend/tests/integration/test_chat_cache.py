"""Redis TTL and wire format, isolated keys; no database or model calls required."""
import os
from time import sleep
from uuid import uuid4

import pytest

from app.storage.redis import cache

pytestmark = pytest.mark.skipif(os.getenv("TEST_REDIS") != "1", reason="Set TEST_REDIS=1")


def test_redis_cache_round_trip_and_expiration():
    key = "ashen:test:chat-cache:" + uuid4().hex
    try:
        assert cache.read(key) is None
        cache.write(key, '{"answer":"Sát thương 255"}', 1)
        assert cache.read(key) == '{"answer":"Sát thương 255"}'
        with cache._client() as client:
            assert 0 <= client.ttl(key) <= 1
        sleep(1.1)
        assert cache.read(key) is None
    finally:
        with cache._client() as client:
            client.delete(key)
