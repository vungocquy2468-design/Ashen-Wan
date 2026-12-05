"""Script Lua hạn mức khách trên Redis thật: nguyên tử, TTL, không tăng khi bị chặn."""
import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from app.storage.redis import rate_limit
from app.storage.redis.cache import _client

pytestmark = pytest.mark.skipif(os.getenv("TEST_REDIS") != "1", reason="Set TEST_REDIS=1")


@pytest.fixture
def keys():
    prefix = "ashen:test:guest:" + uuid4().hex
    names = [f"{prefix}:min", f"{prefix}:day", f"{prefix}:total"]
    yield names
    with _client() as client:
        client.delete(*names)


def test_counts_sets_ttl_and_blocks_without_increment(keys):
    assert rate_limit.consume(keys, [0, 2, 0], [120, 3600, 3600]) == (0, [1, 1, 1])
    assert rate_limit.consume(keys, [0, 2, 0], [120, 3600, 3600]) == (0, [2, 2, 2])
    assert rate_limit.consume(keys, [0, 2, 0], [120, 3600, 3600]) == (2, [])
    with _client() as client:
        assert [int(client.get(key)) for key in keys] == [2, 2, 2]
        assert 0 < client.ttl(keys[0]) <= 120 and 0 < client.ttl(keys[1]) <= 3600


def test_parallel_requests_never_exceed_limit(keys):
    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(lambda _: rate_limit.consume(keys, [0, 5, 0], [120, 60, 60])[0], range(30)))
    assert results.count(0) == 5
    with _client() as client:
        assert int(client.get(keys[1])) == 5
