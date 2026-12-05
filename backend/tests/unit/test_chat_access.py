from unittest.mock import Mock

from fastapi.testclient import TestClient
import pytest

from app.api.dependencies import get_connection, get_current_user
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
        app.dependency_overrides[get_current_user] = lambda: {'role': 'admin', 'chat_blocked': blocked}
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
