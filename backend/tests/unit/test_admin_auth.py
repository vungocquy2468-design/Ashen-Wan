"""Admin decisions use verified server identity and the current allowlist."""
from contextlib import contextmanager

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.api import dependencies
from app.api.routes import auth
from app.services import auth_service as service

SUBJECT = '9007199254740993'
RAW = 'a' * 43


@pytest.fixture
def browser(monkeypatch):
    monkeypatch.setattr(service.settings, 'admin_discord_ids', SUBJECT)
    row = {'user_id': 7, 'display_name': 'Ashen', 'avatar_url': None, 'role': 'user', 'chat_blocked': False,
           'provider': 'discord', 'provider_user_id': SUBJECT}

    @contextmanager
    def connection():
        yield None

    class Engine:
        connect = staticmethod(connection)

    def session_user(conn, digest):
        assert digest == service.token_hash(RAW)
        return row.copy() if row else None

    monkeypatch.setattr(service.accounts, 'session_user', session_user)
    app = FastAPI()
    app.include_router(auth.router, prefix='/api')
    app.dependency_overrides[auth.get_auth_engine] = Engine

    @app.get('/admin-only')
    def admin_only(user: dict = Depends(dependencies.require_admin)):
        return {'user_id': user['user_id']}

    with TestClient(app) as client:
        client.cookies.set('ashen_session', RAW)
        yield client, row


@pytest.mark.parametrize('provider,subject,stored_role,expected', [
    ('discord', SUBJECT, 'user', 'admin'),
    ('discord', '456', 'admin', 'user'),
    ('google', SUBJECT, 'admin', 'user'),
])
def test_admin_role_uses_verified_provider_and_exact_id(browser, provider, subject, stored_role, expected):
    client, row = browser
    row.update(provider=provider, provider_user_id=subject, role=stored_role)
    response = client.get('/api/auth/me', params={'role': 'admin', 'discord_id': SUBJECT},
                          headers={'X-Role': 'admin', 'X-Discord-Id': SUBJECT})
    assert response.status_code == 200 and response.json()['user']['role'] == expected
    assert set(response.json()['user']) == {'user_id', 'display_name', 'avatar_url', 'role', 'chat_blocked'}
    assert response.headers['cache-control'] == 'no-store'
    assert client.get('/admin-only').status_code == (200 if expected == 'admin' else 403)


def test_removing_id_revokes_admin_for_existing_session(browser, monkeypatch):
    client, _ = browser
    assert client.get('/admin-only').status_code == 200
    monkeypatch.setattr(service.settings, 'admin_discord_ids', '')
    assert client.get('/api/auth/me').json()['user']['role'] == 'user'
    response = client.get('/admin-only')
    assert response.status_code == 403 and response.headers['cache-control'] == 'no-store'
    assert client.cookies.get('ashen_session') == RAW


def test_empty_allowlist_never_grants_admin_to_blank_stored_id(browser, monkeypatch):
    client, row = browser
    row['provider_user_id'] = ''
    monkeypatch.setattr(service.settings, 'admin_discord_ids', '')
    assert client.get('/api/auth/me').json()['user']['role'] == 'user'
    assert client.get('/admin-only').status_code == 403


def test_allowlist_matches_whole_ids_including_later_entries(browser, monkeypatch):
    client, _ = browser
    monkeypatch.setattr(service.settings, 'admin_discord_ids', '123,' + SUBJECT)
    assert client.get('/admin-only').status_code == 200
    monkeypatch.setattr(service.settings, 'admin_discord_ids', SUBJECT + '1')
    assert client.get('/admin-only').status_code == 403


def test_admin_guard_rejects_guests_invalid_and_revoked_sessions(browser):
    client, row = browser
    client.cookies.clear()
    assert client.get('/admin-only').status_code == 401
    client.cookies.set('ashen_session', 'invalid')
    assert client.get('/admin-only').status_code == 401
    client.cookies.set('ashen_session', RAW)
    row.clear()
    assert client.get('/admin-only').status_code == 401


def test_admin_guard_fails_closed_when_database_is_unavailable(browser, monkeypatch):
    client, _ = browser

    def unavailable(*args):
        raise SQLAlchemyError('private database details')

    monkeypatch.setattr(service.accounts, 'session_user', unavailable)
    response = client.get('/admin-only')
    assert response.status_code == 503 and 'private' not in response.text
    assert response.headers['cache-control'] == 'no-store'
