"""Short-lived OAuth transactions, bound to a browser and consumed atomically."""
from hashlib import sha256
import json

from app.storage.redis.cache import _client

TTL_SECONDS = 300
CONSUME = """
local value = redis.call('GET', KEYS[1])
if not value then return nil end
if cjson.decode(value).browser_hash ~= ARGV[1] then return nil end
redis.call('DEL', KEYS[1])
return value
"""


def _key(state: str, provider: str = 'google') -> str:
    return f"ashen:oauth:{provider}:" + sha256(state.encode()).hexdigest()


def save(state: str, browser_hash: str, nonce: str, verifier: str, *, provider: str = 'google') -> None:
    payload = json.dumps({"browser_hash": browser_hash, "nonce": nonce, "verifier": verifier})
    with _client() as client:
        if not client.set(_key(state, provider), payload, ex=TTL_SECONDS, nx=True):
            raise ValueError("OAuth transaction collision")


def consume(state: str, browser_hash: str, *, provider: str = 'google') -> dict[str, str] | None:
    with _client() as client:
        value = client.eval(CONSUME, 1, _key(state, provider), browser_hash)
    return json.loads(value) if value else None
