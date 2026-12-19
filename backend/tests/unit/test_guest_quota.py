from datetime import datetime
from unittest.mock import Mock

from fastapi import Request
from fastapi.testclient import TestClient
import pytest

from app.api import client_ip
from app.api.dependencies import get_connection, get_optional_user
from app.api.routes import chat
from app.api.schemas.chat import ChatResponse
from app.config import settings
from app.main import app
from app.services import auth_service, guest_quota
from app.storage.qdrant.client import get_client
from app.storage.redis.rate_limit import RateLimitUnavailable

VN = guest_quota.TIMEZONE


def make_request(headers: dict[str, str] | None = None, client: str = "172.20.0.5") -> Request:
    raw = [(name.lower().encode(), value.encode()) for name, value in (headers or {}).items()]
    return Request({"type": "http", "headers": raw, "client": (client, 1234)})


class FakeRedis:
    """Mô phỏng script Lua: kiểm mọi giới hạn rồi mới tăng."""

    def __init__(self):
        self.counts: dict[str, int] = {}
        self.ttls: dict[str, int] = {}

    def consume(self, keys, limits, ttls):
        for index, (key, limit) in enumerate(zip(keys, limits), 1):
            if limit and self.counts.get(key, 0) >= limit:
                return index, []
        for key, ttl in zip(keys, ttls):
            self.counts[key] = self.counts.get(key, 0) + 1
            self.ttls.setdefault(key, ttl)
        return 0, [self.counts[key] for key in keys]


@pytest.fixture
def redis(monkeypatch):
    fake = FakeRedis()
    monkeypatch.setattr(guest_quota.rate_limit, "consume", fake.consume)
    return fake


@pytest.fixture
def limits(monkeypatch):
    def set_limits(per_minute=3, daily=10, total=100):
        monkeypatch.setattr(settings, "guest_per_minute", per_minute)
        monkeypatch.setattr(settings, "guest_daily_limit", daily)
        monkeypatch.setattr(settings, "guest_daily_total", total)
    set_limits()
    return set_limits


def test_discord_quota_is_separate_from_website(redis, limits, monkeypatch):
    limits(per_minute=1, daily=1, total=1)
    monkeypatch.setattr(settings, "discord_bot_per_minute", 1)
    monkeypatch.setattr(settings, "discord_bot_daily_limit", 2)
    monkeypatch.setattr(settings, "discord_bot_daily_total", 3)
    now = datetime(2026, 12, 19, 10, tzinfo=VN)
    assert guest_quota.consume("user", now).allowed
    assert guest_quota.consume_discord("user", now).allowed
    assert guest_quota.consume_discord("user", now).reason == "discord_rate_limit"
    assert guest_quota.consume("other_user", now).reason == "guest_total_limit"
    assert guest_quota.consume_discord("other_user", now).allowed


# --- Nhận diện khách ---

@pytest.mark.parametrize("hops,forwarded,expected", [
    (1, "192.168.1.50", "192.168.1.50"),
    # Khách tự gửi IP giả ở đầu; Vite nối IP thật vào cuối.
    (1, "6.6.6.6, 192.168.1.50", "192.168.1.50"),
    # VPS: Caddy ghi IP khách, Vite nối IP của Caddy.
    (2, "6.6.6.6, 113.161.1.2, 172.18.0.3", "113.161.1.2"),
    (2, "172.18.0.3", "172.20.0.5"),  # Thiếu lớp: dùng địa chỉ kết nối.
    (0, "6.6.6.6", "172.20.0.5"),  # Không proxy: bỏ qua header.
    (1, "not-an-ip", "172.20.0.5"),
    (1, "::ffff:192.168.1.50", "192.168.1.50"),
    (1, "2001:db8:1:2:3:4:5:6", "2001:db8:1:2::/64"),
])
def test_client_ip_trusts_only_proxy_appended_entries(monkeypatch, hops, forwarded, expected):
    monkeypatch.setattr(settings, "trusted_proxy_hops", hops)
    monkeypatch.setattr(settings, "client_ip_header", "")
    assert client_ip.client_ip(make_request({"X-Forwarded-For": forwarded})) == expected


def test_client_ip_header_wins_when_configured(monkeypatch):
    monkeypatch.setattr(settings, "client_ip_header", "CF-Connecting-IP")
    request = make_request({"CF-Connecting-IP": "113.161.1.2", "X-Forwarded-For": "6.6.6.6"})
    assert client_ip.client_ip(request) == "113.161.1.2"
    assert client_ip.client_ip(make_request({"X-Forwarded-For": "6.6.6.6"})) == "172.20.0.5"


def test_guest_key_uses_visitor_id_only_when_configured_and_valid(monkeypatch):
    monkeypatch.setattr(settings, "trusted_proxy_hops", 1)
    monkeypatch.setattr(settings, "client_ip_header", "")
    headers = {"X-Forwarded-For": "172.20.0.1", "X-Visitor-Id": "A1B2C3"}
    monkeypatch.setattr(settings, "guest_client_key", "ip")
    assert client_ip.guest_key(make_request(headers)) == "ip:172.20.0.1"
    monkeypatch.setattr(settings, "guest_client_key", "visitor")
    assert client_ip.guest_key(make_request(headers)) == "v:a1b2c3"
    assert client_ip.guest_key(make_request({**headers, "X-Visitor-Id": "x:*"})) == "ip:172.20.0.1"


def test_log_ip_is_masked_in_production(monkeypatch):
    monkeypatch.setattr(settings, "trusted_proxy_hops", 1)
    monkeypatch.setattr(settings, "client_ip_header", "")
    request = make_request({"X-Forwarded-For": "113.161.1.2"})
    monkeypatch.setattr(settings, "auth_mode", "development")
    assert client_ip.masked_ip(request) == "113.161.1.2"
    monkeypatch.setattr(settings, "auth_mode", "production")
    assert client_ip.masked_ip(request) == "113.161.x.x"
    assert client_ip.masked_ip(make_request({"X-Forwarded-For": "2001:db8:1:2::9"})) == "2001:db8:…"


# --- Bộ đếm ---

def test_per_minute_limit_then_next_minute(redis, limits):
    now = datetime(2026, 12, 5, 10, 0, 15, tzinfo=VN)
    results = [guest_quota.consume("v:a1b2c3", now) for _ in range(4)]
    assert [result.allowed for result in results] == [True, True, True, False]
    assert results[2].remaining == 7
    assert results[3].reason == "guest_rate_limit" and results[3].retry_after == 45
    later = datetime(2026, 12, 5, 10, 1, 0, tzinfo=VN)
    assert guest_quota.consume("v:a1b2c3", later).allowed


def test_daily_limit_resets_at_vietnam_midnight(redis, limits):
    limits(per_minute=0, daily=2)
    night = datetime(2026, 12, 5, 23, 59, 30, tzinfo=VN)
    assert [guest_quota.consume("ip:1.1.1.1", night).allowed for _ in range(2)] == [True, True]
    blocked = guest_quota.consume("ip:1.1.1.1", night)
    assert (blocked.allowed, blocked.reason, blocked.retry_after, blocked.remaining) == (False, "guest_daily_limit", 30, 0)
    assert guest_quota.consume("ip:2.2.2.2", night).allowed  # Khách khác vẫn còn lượt.
    assert guest_quota.consume("ip:1.1.1.1", datetime(2026, 12, 6, 0, 0, 1, tzinfo=VN)).allowed


def test_total_limit_blocks_every_guest(redis, limits):
    limits(per_minute=0, daily=10, total=2)
    now = datetime(2026, 12, 5, 12, 0, tzinfo=VN)
    assert guest_quota.consume("ip:1.1.1.1", now).remaining == 1  # min(còn riêng 9, còn chung 1)
    assert guest_quota.consume("ip:2.2.2.2", now).allowed
    assert guest_quota.consume("ip:3.3.3.3", now).reason == "guest_total_limit"


def test_zero_disables_a_limit(redis, limits):
    limits(per_minute=0, daily=0, total=0)
    results = [guest_quota.consume("ip:1.1.1.1") for _ in range(50)]
    assert all(result.allowed and result.remaining is None for result in results)


def test_blocked_request_does_not_increase_counters(redis, limits):
    limits(per_minute=1)
    now = datetime(2026, 12, 5, 12, 0, tzinfo=VN)
    guest_quota.consume("ip:1.1.1.1", now)
    before = dict(redis.counts)
    assert not guest_quota.consume("ip:1.1.1.1", now).allowed
    assert redis.counts == before
    assert set(redis.ttls.values()) == {120, 48 * 3600}


# --- Route chat ---

@pytest.fixture
def guest_client(monkeypatch, limits):
    answer = Mock(return_value=ChatResponse(answer="Ok", sources=[], insufficient_evidence=True,
                                           mode="agentic", warnings=[]))
    monkeypatch.setattr(chat, "answer_question", answer)
    monkeypatch.setattr(chat, "count_question", Mock())
    monkeypatch.setattr(auth_service, "current_user", lambda *args: None)
    monkeypatch.setattr(settings, "guest_chat_enabled", True)
    monkeypatch.setattr(settings, "guest_client_key", "visitor")
    app.dependency_overrides[get_connection] = lambda: None
    app.dependency_overrides[get_client] = lambda: None
    try:
        with TestClient(app) as client:
            client.answer = answer
            yield client
    finally:
        app.dependency_overrides.clear()


def ask(client, visitor="a1b2c3"):
    return client.post("/api/chat", json={"query": "Fire Keeper"}, headers={"X-Visitor-Id": visitor})


def test_guest_over_limit_gets_429_without_model_call(guest_client, redis, limits):
    limits(per_minute=0, daily=2)
    first = ask(guest_client)
    assert first.status_code == 200 and first.json()["guest_remaining"] == 1
    assert ask(guest_client).json()["guest_remaining"] == 0
    blocked = ask(guest_client)
    assert blocked.status_code == 429 and blocked.json()["detail"] == "guest_daily_limit"
    assert int(blocked.headers["retry-after"]) > 0
    assert guest_client.answer.call_count == 2
    assert ask(guest_client, "d4e5f6").status_code == 200


def test_invalid_body_is_not_counted(guest_client, redis):
    assert guest_client.post("/api/chat", json={"query": " "}).status_code == 422
    assert redis.counts == {}


def test_guest_gets_503_when_redis_is_down(guest_client, monkeypatch):
    monkeypatch.setattr(guest_quota.rate_limit, "consume", Mock(side_effect=RateLimitUnavailable()))
    assert ask(guest_client).status_code == 503
    guest_client.answer.assert_not_called()


def test_accounts_skip_guest_quota(guest_client, monkeypatch):
    consume = Mock(side_effect=AssertionError("accounts must not use guest quota"))
    monkeypatch.setattr(guest_quota.rate_limit, "consume", consume)
    app.dependency_overrides[get_optional_user] = lambda: {"user_id": "7", "role": "user", "chat_blocked": False}
    response = ask(guest_client)
    assert response.status_code == 200 and response.json()["guest_remaining"] is None
    consume.assert_not_called()
