import logging
from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient

from app import middleware
from app.api.dependencies import get_connection, get_optional_user
from app.api.routes import chat
from app.api.schemas.chat import ChatResponse
from app.main import app
from app.rag.embeddings import EmbeddingError
from app.rag.generator import ModelError
from app.storage.qdrant.client import get_client


@pytest.fixture
def counted(monkeypatch):
    record = Mock()
    monkeypatch.setattr(chat, 'count_question', record)
    return record


@pytest.fixture
def client(counted):
    app.dependency_overrides[get_optional_user] = lambda: {'user_id': '7', 'role': 'user', 'chat_blocked': False}
    app.dependency_overrides[get_connection] = lambda: None
    app.dependency_overrides[get_client] = lambda: None
    try:
        with TestClient(app) as value:
            yield value
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def access_log(caplog):
    middleware.logger.addHandler(caplog.handler)
    caplog.set_level(logging.INFO, logger=middleware.logger.name)
    yield caplog
    middleware.logger.removeHandler(caplog.handler)


@pytest.mark.parametrize("payload", [None, {}, {"query": " "}, {"query": "x" * 4001},
                                      {"query": "x", "limit": 0}, {"query": "x", "limit": 6},
                                      {"query": "x", "table_name": ""}, {"query": "x", "unknown": True}])
def test_chat_validates_request(client, payload):
    assert client.post("/api/chat", json=payload).status_code == 422


def test_chat_passes_trimmed_query(client, monkeypatch):
    answer = Mock(return_value=ChatResponse(answer="Insufficient evidence", sources=[],
                                           insufficient_evidence=True, mode="semantic", warnings=[]))
    monkeypatch.setattr(chat, "answer_question", answer)
    response = client.post("/api/chat", json={"query": "  Fire Keeper  ", "limit": 3, "table_name": "npcs"})
    assert response.status_code == 200
    answer.assert_called_once_with(None, None, "Fire Keeper", 3, "npcs", history=[])
    assert "ChatResponse" in str(client.get("/openapi.json").json())


def test_chat_passes_history_and_limits_it_to_two_turns(client, monkeypatch):
    answer = Mock(return_value=ChatResponse(answer="Ok", sources=[], insufficient_evidence=True,
                                           mode="semantic", warnings=[]))
    monkeypatch.setattr(chat, "answer_question", answer)
    history = [{"question": "Fire Keeper ở đâu?", "answer": "Ở Firelink Shrine."}]
    assert client.post("/api/chat", json={"query": "Nó bán gì?", "history": history}).status_code == 200
    assert answer.call_args.kwargs["history"] == history
    too_many = [{"question": f"Q{index}"} for index in range(3)]
    assert client.post("/api/chat", json={"query": "x", "history": too_many}).status_code == 422


def test_chat_can_bypass_cache_for_fresh_evaluation(client, monkeypatch):
    answer = Mock(return_value=ChatResponse(answer="Ok", sources=[], insufficient_evidence=True,
                                           mode="agentic", warnings=[]))
    monkeypatch.setattr(chat, "answer_question", answer)
    result = client.post("/api/chat", json={"query": "Claymore?", "use_cache": False})
    assert result.status_code == 200 and answer.call_args.kwargs["use_cache"] is False
    assert result.json()["http_requests"] == 0 and result.json()["cache_hit"] is False


def test_chat_exposes_clarification_options(client, monkeypatch):
    options = [{"name": "Rosaria, Mother of Rebirth", "table_name": "npcs"},
               {"name": "Soul of Rosaria", "table_name": "items"}]
    monkeypatch.setattr(chat, "answer_question", Mock(return_value=ChatResponse(
        answer="Bạn đang hỏi về đối tượng nào?", sources=[], insufficient_evidence=True,
        mode="structured", warnings=[], needs_clarification=True, clarification_options=options)))
    response = client.post("/api/chat", json={"query": "Rosaria"})
    assert response.status_code == 200
    assert response.json()["needs_clarification"] is True
    assert response.json()["clarification_options"] == options


def test_swagger_example_does_not_send_placeholder_table_name(client):
    schema = client.get("/openapi.json").json()["components"]["schemas"]["ChatRequest"]
    assert schema["examples"] == [{"query": "Rosaria có thể giúp gì cho người chơi?"}]


@pytest.mark.parametrize("error,expected", [(ModelError("Quota exceeded", 429), 429),
    (ModelError("Timed out", 504), 504), (ModelError("Invalid answer", 502), 502),
    (EmbeddingError("private embedding config"), 503), (httpx.ConnectError("private address"), 503)])
def test_chat_errors_are_safe(client, monkeypatch, error, expected):
    monkeypatch.setattr(chat, "answer_question", Mock(side_effect=error))
    response = client.post("/api/chat", json={"query": "Fire Keeper"})
    assert response.status_code == expected
    assert "private" not in response.text


@pytest.mark.parametrize("requests", [1, 2, 3, 4, 5, 6])
def test_terminal_log_shows_the_same_agent_requests_as_the_response(client, monkeypatch, access_log, requests):
    monkeypatch.setattr(chat, "answer_question", Mock(return_value=ChatResponse(
        answer="Ok", sources=[], insufficient_evidence=False, mode="agentic", warnings=[], requests=requests)))
    response = client.post("/api/chat", json={"query": "Fire Keeper là ai?"})
    assert response.status_code == 200 and response.json()["requests"] == requests
    [line] = [record.message for record in access_log.records if record.name == middleware.logger.name]
    assert f"requests={requests}" in line and '"Fire Keeper là ai?"' in line
    client.get("/api/health")
    assert "requests=" not in access_log.messages[-1]


def test_terminal_log_does_not_claim_zero_requests_when_model_fails(client, monkeypatch, access_log):
    monkeypatch.setattr(chat, "answer_question", Mock(side_effect=ModelError("Quota exceeded", 429)))
    assert client.post("/api/chat", json={"query": "Fire Keeper là ai?"}).status_code == 429
    [line] = [record.message for record in access_log.records if record.name == middleware.logger.name]
    assert "requests=?" in line.split() and "requests=0" not in line.split()


def test_only_valid_authorized_questions_are_counted(client, counted, monkeypatch):
    monkeypatch.setattr(chat, 'answer_question', Mock(side_effect=ModelError('down', status_code=502)))
    assert client.post('/api/chat', json={'query': ' '}).status_code == 422
    counted.assert_not_called()
    assert client.post('/api/chat', json={'query': 'Fire Keeper'}).status_code == 502
    assert counted.call_args.args[1] == 7
