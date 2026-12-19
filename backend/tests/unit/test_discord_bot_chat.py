from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api.dependencies import get_connection
from app.api.routes import chat
from app.api.schemas.chat import ChatResponse
from app.config import settings
from app.main import app
from app.services.guest_quota import consume_discord
from app.storage.postgres.discord_bot import BotState
from app.storage.qdrant.client import get_client


GUILD = "111111111111111111"
ADMIN = "222222222222222222"
MEMBER = "333333333333333333"
KEY = "a" * 40
HEADERS = {"Authorization": f"Bearer {KEY}"}


def payload(user=ADMIN, guild=GUILD):
    return {"query": "Fire Keeper", "guild_id": guild, "discord_user_id": user}


@pytest.fixture
def bot(monkeypatch):
    monkeypatch.setattr(settings, "discord_bot_api_key", SecretStr(KEY))
    monkeypatch.setattr(settings, "discord_guild_id", GUILD)
    monkeypatch.setattr(settings, "discord_bot_admin_only", True)
    monkeypatch.setattr(settings, "admin_discord_ids", ADMIN)
    monkeypatch.setattr(settings, "guest_chat_enabled", False)
    answer = Mock(return_value=ChatResponse(answer="Có nguồn", sources=[], insufficient_evidence=False,
                                           mode="agentic", warnings=[], requests=2))
    quota = Mock(return_value=chat.guest_quota.QuotaResult(True, remaining=9))
    account = Mock(return_value=None)
    counted = Mock()
    monkeypatch.setattr(chat, "answer_question", answer)
    monkeypatch.setattr(chat.guest_quota, "consume_discord", quota)
    monkeypatch.setattr(chat.auth_service, "discord_chat_account", account)
    monkeypatch.setattr(chat.discord_control, "get_state", Mock(return_value=BotState()))
    monkeypatch.setattr(chat, "count_question", counted)
    app.dependency_overrides[get_connection] = lambda: None
    app.dependency_overrides[get_client] = lambda: None
    try:
        with TestClient(app) as client:
            yield client, answer, quota, account, counted
    finally:
        app.dependency_overrides.clear()


def test_discord_bot_requires_secret_and_guild_and_admin(bot):
    client, answer, quota, _, _ = bot
    assert client.post("/api/chat/discord", json=payload()).status_code == 401
    assert client.post("/api/chat/discord", json=payload(),
                       headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.post("/api/chat/discord", json=payload(guild=MEMBER), headers=HEADERS).status_code == 403
    assert client.post("/api/chat/discord", json=payload(user=MEMBER), headers=HEADERS).status_code == 403
    answer.assert_not_called()
    quota.assert_not_called()


def test_discord_chat_respects_web_blocked_account(bot):
    client, answer, quota, account, counted = bot
    account.return_value = {"user_id": 12, "chat_blocked": True}
    assert client.post("/api/chat/discord", json=payload(), headers=HEADERS).status_code == 403
    answer.assert_not_called()
    quota.assert_not_called()
    counted.assert_not_called()


def test_discord_chat_uses_existing_agent_and_own_quota(bot):
    client, answer, quota, account, counted = bot
    account.return_value = {"user_id": 12, "chat_blocked": False}
    result = client.post("/api/chat/discord", json=payload(), headers=HEADERS)
    assert result.status_code == 200
    assert result.json()["requests"] == 2
    assert result.json()["discord_remaining"] == 9
    quota.assert_called_once_with(ADMIN)
    answer.assert_called_once()
    assert counted.call_args.args[1] == 12


def test_discord_guest_mode_is_independent_of_web_guest_access(bot, monkeypatch):
    client, answer, quota, _, counted = bot
    monkeypatch.setattr(settings, "discord_bot_admin_only", False)
    assert client.post("/api/chat/discord", json=payload(user=MEMBER), headers=HEADERS).status_code == 200
    quota.assert_called_once_with(MEMBER)
    answer.assert_called_once()
    counted.assert_not_called()


def test_discord_quota_denial_and_unavailable_do_not_call_model(bot):
    client, answer, quota, _, _ = bot
    quota.return_value = chat.guest_quota.QuotaResult(False, "discord_daily_limit", 60)
    response = client.post("/api/chat/discord", json=payload(), headers=HEADERS)
    assert response.status_code == 429 and response.headers["Retry-After"] == "60"
    quota.side_effect = chat.guest_quota.RateLimitUnavailable
    assert client.post("/api/chat/discord", json=payload(), headers=HEADERS).status_code == 503
    answer.assert_not_called()


@pytest.mark.parametrize("channel_id", [None, "456"])
def test_discord_unlimited_chat_skips_redis_quota(bot, monkeypatch, channel_id):
    client, answer, quota, _, _ = bot
    monkeypatch.setattr(settings, "discord_bot_per_minute", 0)
    monkeypatch.setattr(settings, "discord_bot_daily_limit", 0)
    monkeypatch.setattr(settings, "discord_bot_daily_total", 0)
    monkeypatch.setattr(chat.discord_control, "get_state", Mock(return_value=BotState(True, channel_id)))
    redis_quota = Mock(side_effect=chat.guest_quota.RateLimitUnavailable)
    monkeypatch.setattr(chat.guest_quota.rate_limit, "consume", redis_quota)
    quota.side_effect = consume_discord
    for _ in range(12):
        result = client.post("/api/chat/discord", json={**payload(), "chat_channel_id": channel_id}, headers=HEADERS)
        assert result.status_code == 200
        assert result.json()["discord_remaining"] is None
    assert answer.call_count == 12
    redis_quota.assert_not_called()


def test_discord_route_disabled_without_secret(bot, monkeypatch):
    client, answer, quota, _, _ = bot
    monkeypatch.setattr(settings, "discord_bot_api_key", SecretStr(""))
    assert client.post("/api/chat/discord", json=payload(), headers=HEADERS).status_code == 503
    answer.assert_not_called()
    quota.assert_not_called()


def test_disabled_ask_rejects_before_account_quota_or_model(bot, monkeypatch):
    client, answer, quota, account, counted = bot
    monkeypatch.setattr(chat.discord_control, "get_state", Mock(return_value=BotState(False)))
    response = client.post("/api/chat/discord", json=payload(), headers=HEADERS)
    assert response.status_code == 423
    account.assert_not_called()
    quota.assert_not_called()
    counted.assert_not_called()
    answer.assert_not_called()


def test_ask_control_is_admin_only_and_does_not_call_model(bot, monkeypatch):
    client, answer, quota, _, _ = bot
    monkeypatch.setattr(settings, "discord_bot_admin_only", False)
    control = Mock(return_value=BotState(False))
    monkeypatch.setattr(chat.discord_control, "control", control)
    body = {"guild_id": GUILD, "discord_user_id": ADMIN, "action": "off"}
    assert client.post("/api/chat/discord/control", json=body).status_code == 401
    assert client.post("/api/chat/discord/control", json={**body, "guild_id": MEMBER}, headers=HEADERS).status_code == 403
    assert client.post("/api/chat/discord/control", json={**body, "discord_user_id": MEMBER}, headers=HEADERS).status_code == 403
    control.assert_not_called()
    response = client.post("/api/chat/discord/control", json=body, headers=HEADERS)
    assert response.status_code == 200 and response.json() == {"ask_enabled": False, "bot_enabled": False, "chat_channel_id": None}
    assert control.call_args.args[1:] == (GUILD, "off", "bot", None)
    quota.assert_not_called()
    answer.assert_not_called()


def test_ask_control_on_and_status_use_only_control_service(bot, monkeypatch):
    client, answer, quota, _, _ = bot
    control = Mock(return_value=BotState())
    monkeypatch.setattr(chat.discord_control, "control", control)
    for action in ("on", "status"):
        response = client.post("/api/chat/discord/control",
                               json={"guild_id": GUILD, "discord_user_id": ADMIN, "action": action}, headers=HEADERS)
        assert response.status_code == 200 and response.json() == {"ask_enabled": True, "bot_enabled": True, "chat_channel_id": None}
        assert control.call_args.args[1:] == (GUILD, action, "bot", None)
    quota.assert_not_called()
    answer.assert_not_called()


def test_registration_reads_persisted_ask_state_with_bot_key(bot, monkeypatch):
    client, answer, quota, _, _ = bot
    state = Mock(return_value=BotState(False))
    monkeypatch.setattr(chat.discord_control, "get_state", state)
    url = "/api/chat/discord/control"
    assert client.get(url, params={"guild_id": GUILD}).status_code == 401
    assert client.get(url, params={"guild_id": MEMBER}, headers=HEADERS).status_code == 403
    state.assert_not_called()
    response = client.get(url, params={"guild_id": GUILD}, headers=HEADERS)
    assert response.status_code == 200 and response.json() == {"ask_enabled": False, "bot_enabled": False, "chat_channel_id": None}
    assert state.call_args.args[1] == GUILD
    quota.assert_not_called()
    answer.assert_not_called()


@pytest.mark.parametrize("enabled", [False, True])
@pytest.mark.parametrize("saved_channel", [None, "456"])
@pytest.mark.parametrize("source_channel", [None, "456", "789"])
def test_bot_switch_and_input_mode_gate_chat_before_quota(bot, monkeypatch, enabled, saved_channel, source_channel):
    client, answer, quota, _, _ = bot
    monkeypatch.setattr(chat.discord_control, "get_state", Mock(return_value=BotState(enabled, saved_channel)))
    response = client.post("/api/chat/discord", json={**payload(), "chat_channel_id": source_channel}, headers=HEADERS)
    allowed = enabled and saved_channel == source_channel
    assert response.status_code == (200 if allowed else 423)
    assert answer.call_count == quota.call_count == int(allowed)


def test_direct_mode_requires_channel_and_admin_and_preserves_disabled_state(bot, monkeypatch):
    client, answer, quota, _, _ = bot
    control = Mock(return_value=BotState(False, "456"))
    monkeypatch.setattr(chat.discord_control, "control", control)
    body = {"guild_id": GUILD, "discord_user_id": ADMIN, "target": "ask", "action": "off"}
    url = "/api/chat/discord/control"
    assert client.post(url, json=body, headers=HEADERS).status_code == 422
    body["channel_id"] = "456"
    assert client.post(url, json={**body, "discord_user_id": MEMBER}, headers=HEADERS).status_code == 403
    control.assert_not_called()
    response = client.post(url, json=body, headers=HEADERS)
    assert response.json() == {"bot_enabled": False, "ask_enabled": False, "chat_channel_id": "456"}
    assert control.call_args.args[1:] == (GUILD, "off", "ask", "456")
    quota.assert_not_called()
    answer.assert_not_called()
