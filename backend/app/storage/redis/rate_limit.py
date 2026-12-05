"""Bộ đếm hạn mức trong Redis: kiểm mọi giới hạn rồi mới tăng, trong một script nguyên tử."""
from redis.exceptions import RedisError

from app.storage.redis.cache import _client

# KEYS: các bộ đếm. ARGV: n giới hạn (0 = không giới hạn) rồi n TTL giây.
# Trả {0, đếm1..đếmn} khi được phép, {i} khi bộ đếm thứ i đã chạm giới hạn (không tăng gì).
CONSUME = """
local n = #KEYS
for i = 1, n do
  local limit = tonumber(ARGV[i])
  if limit > 0 and tonumber(redis.call('GET', KEYS[i]) or '0') >= limit then
    return {i}
  end
end
local result = {0}
for i = 1, n do
  local count = redis.call('INCR', KEYS[i])
  if count == 1 then redis.call('EXPIRE', KEYS[i], ARGV[n + i]) end
  result[i + 1] = count
end
return result
"""


class RateLimitUnavailable(Exception):
    """Redis không đếm được; caller quyết định chặn hay cho qua."""


def consume(keys: list[str], limits: list[int], ttls: list[int]) -> tuple[int, list[int]]:
    """(0, số đếm mới) khi được phép; (vị trí 1-based của giới hạn đã chạm, []) khi bị chặn."""
    if not len(keys) == len(limits) == len(ttls):
        raise ValueError("keys, limits and ttls must have the same length")
    try:
        with _client() as client:
            blocked, *counts = client.eval(CONSUME, len(keys), *keys, *limits, *ttls)
    except RedisError as error:
        raise RateLimitUnavailable from error
    return int(blocked), [int(count) for count in counts]
