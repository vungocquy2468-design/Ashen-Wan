import logging

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
import pytest

from app import middleware


@pytest.fixture
def access_log(caplog):
    middleware.logger.addHandler(caplog.handler)
    caplog.set_level(logging.INFO, logger=middleware.logger.name)
    yield caplog
    middleware.logger.removeHandler(caplog.handler)


def make_client() -> TestClient:
    app = FastAPI()
    app.middleware("http")(middleware.log_requests)

    @app.post("/api/chat")
    def chat(request: Request) -> dict[str, str]:
        middleware.note_query(request, "Estus Shard " + "x" * 200)
        return {}

    @app.get("/api/fail")
    def fail() -> None:
        raise RuntimeError

    return TestClient(app, raise_server_exceptions=False)


def test_logs_one_line_per_call_with_host_visitor_status_and_short_query(access_log):
    make_client().post("/api/chat", headers={"X-Forwarded-Host": "26.208.111.151:25173", "X-Visitor-Id": "a1b2c3"})
    [line] = access_log.messages
    assert line.startswith("26.208.111.151") and "khách a1b2c3" in line and "POST /api/chat → 200" in line
    assert '"Estus Shard x' in line and line.endswith('…"')


def test_header_values_cannot_forge_log_lines(access_log):
    make_client().post("/api/chat", headers={"X-Visitor-Id": "x; GET /admin 200"})
    [line] = access_log.messages
    assert "khách xGETadmin200" in line
    assert line.startswith("testserver")  # Không có X-Forwarded-Host thì dùng Host.


def test_logs_failed_calls_as_500(access_log):
    make_client().get("/api/fail")
    assert "GET /api/fail → 500" in access_log.messages[0]
