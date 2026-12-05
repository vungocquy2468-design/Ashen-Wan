from unittest.mock import Mock

from fastapi.testclient import TestClient
import pytest

from app.api.dependencies import get_connection, get_optional_user
from app.api.routes import chat
from app.main import app
from app.services import auth_service
from app.storage.qdrant.client import get_client


@pytest.mark.parametrize('blocked,status', [(None, 401), (True, 403)])
def test_chat_rejects_before_retrieval_or_model(monkeypatch, blocked, status):
    retrieval = Mock(return_value=None)
    answer = Mock()
    def get_retrieval():
        return retrieval()
    monkeypatch.setattr(chat, 'answer_question', answer)
    counted = Mock()
    monkeypatch.setattr(chat, 'count_question', counted)
    monkeypatch.setattr(auth_service, 'current_user', lambda *args: None)
    app.dependency_overrides[get_connection] = get_retrieval
    app.dependency_overrides[get_client] = get_retrieval
    if blocked is not None:
        app.dependency_overrides[get_optional_user] = lambda: {'role': 'admin', 'chat_blocked': blocked}
    try:
        with TestClient(app) as client:
            response = client.post('/api/chat', json={'query': 'Fire Keeper'})
        assert response.status_code == status
        assert response.headers['cache-control'] == 'no-store'
        retrieval.assert_not_called()
        answer.assert_not_called()
        counted.assert_not_called()
    finally:
        app.dependency_overrides.clear()


def test_guest_chat_only_when_enabled_and_never_counted(monkeypatch):
    from app.api.schemas.chat import ChatResponse
    from app.config import settings
    answer = Mock(return_value=ChatResponse(answer='Ok', sources=[], insufficient_evidence=True,
                                           mode='agentic', warnings=[]))
    counted = Mock()
    monkeypatch.setattr(chat, 'answer_question', answer)
    monkeypatch.setattr(chat, 'count_question', counted)
    monkeypatch.setattr(auth_service, 'current_user', lambda *args: None)
    # Hạn mức khách có test riêng (test_guest_quota.py); ở đây không chạm Redis thật.
    monkeypatch.setattr(chat.guest_quota, 'consume', lambda key: chat.guest_quota.QuotaResult(True, remaining=9))
    app.dependency_overrides[get_connection] = lambda: None
    app.dependency_overrides[get_client] = lambda: None
    try:
        with TestClient(app) as client:
            monkeypatch.setattr(settings, 'guest_chat_enabled', False)
            assert client.post('/api/chat', json={'query': 'Fire Keeper'}).status_code == 401
            monkeypatch.setattr(settings, 'guest_chat_enabled', True)
            assert client.post('/api/chat', json={'query': 'Fire Keeper'}).status_code == 200
            assert client.get('/api/auth/config').json()['guest_enabled'] is True
            # Khách không mở được trang quản trị.
            assert client.get('/api/admin/accounts').status_code == 401
        answer.assert_called_once()
        counted.assert_not_called()
    finally:
        app.dependency_overrides.clear()


def test_blocked_account_stays_blocked_when_guest_chat_is_enabled(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, 'guest_chat_enabled', True)
    answer = Mock()
    monkeypatch.setattr(chat, 'answer_question', answer)
    app.dependency_overrides[get_optional_user] = lambda: {'user_id': '7', 'role': 'user', 'chat_blocked': True}
    app.dependency_overrides[get_connection] = lambda: None
    app.dependency_overrides[get_client] = lambda: None
    try:
        with TestClient(app) as client:
            assert client.post('/api/chat', json={'query': 'Fire Keeper'}).status_code == 403
        answer.assert_not_called()
    finally:
        app.dependency_overrides.clear()
