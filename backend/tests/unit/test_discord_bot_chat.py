from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api.dependencies import get_connection
from app.api.routes import chat
from app.api.schemas.chat import ChatResponse
from app.config import settings
from app.main import app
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


def test_discord_route_disabled_without_secret(bot, monkeypatch):
    client, answer, quota, _, _ = bot
    monkeypatch.setattr(settings, "discord_bot_api_key", SecretStr(""))
    assert client.post("/api/chat/discord", json=payload(), headers=HEADERS).status_code == 503
    answer.assert_not_called()
    quota.assert_not_called()
