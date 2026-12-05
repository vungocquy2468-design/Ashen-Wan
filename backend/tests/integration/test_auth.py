"""Real PostgreSQL/Redis, signed provider HTTP fixtures only; never calls Google/OpenAI."""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
import os
from secrets import token_urlsafe
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
import pytest
from sqlalchemy import delete, insert, select, update

from app.api.routes import auth
from app.services import auth_service as service
from app.storage.postgres import accounts
from app.storage.postgres.connection import get_engine
from app.storage.postgres.models import metadata, sessions, users
from app.storage.redis import oauth_state


@pytest.fixture
def database():
    if os.getenv('TEST_POSTGRES') != '1':
        pytest.skip('Set TEST_POSTGRES=1')
    engine = get_engine()
    schema = 'auth_test_' + uuid4().hex
    with engine.begin() as conn:
        conn.exec_driver_sql(f'CREATE SCHEMA {schema}')
    isolated = engine.execution_options(schema_translate_map={None: schema})
    try:
        metadata.create_all(isolated, tables=[users, sessions])
        yield isolated
    finally:
        with engine.begin() as conn:
            conn.exec_driver_sql(f'DROP SCHEMA {schema} CASCADE')
        engine.dispose()


@pytest.mark.parametrize('provider,subject,expected', [
    ('discord', '9007199254740993', 'admin'),
    ('discord', '456', 'user'),
    ('google', '9007199254740993', 'user'),
])
def test_admin_allowlist_uses_database_identity_and_revokes_open_sessions(database, monkeypatch, provider, subject, expected):
    monkeypatch.setattr(service.settings, 'admin_discord_ids', '9007199254740993')
    raw = token_urlsafe(32)
    profile = {'provider_user_id': subject, 'display_name': 'Admin fixture', 'avatar_url': None}
    with database.begin() as conn:
        user = accounts.upsert_user(conn, provider, profile)
        conn.execute(update(users).where(users.c.user_id == user['user_id']).values(role='admin'))
        accounts.add_session(conn, service.token_hash(raw), user['user_id'], datetime.now(UTC) + timedelta(hours=1))
        stored = accounts.session_user(conn, service.token_hash(raw))
        assert stored['provider'] == provider and stored['provider_user_id'] == subject
    current = service.current_user(database, raw)
    assert current['role'] == expected
    assert 'provider' not in current and 'provider_user_id' not in current
    monkeypatch.setattr(service.settings, 'admin_discord_ids', '')
    assert service.current_user(database, raw)['role'] == 'user'
    with database.connect() as conn:
        assert conn.scalar(select(users.c.role).where(users.c.user_id == user['user_id'])) == 'admin'


def test_account_upsert_preserves_role_and_session_expiry_revocation(database):
    profile = {'provider_user_id': uuid4().hex, 'display_name': 'First name', 'avatar_url': None}
    raw = token_urlsafe(32)
    with database.begin() as conn:
        first = accounts.upsert_user(conn, "google", profile)
        assert first['role'] == 'user'
        conn.execute(update(users).where(users.c.user_id == first['user_id']).values(role='admin'))
        second = accounts.upsert_user(conn, "google", profile | {'display_name': 'New name'})
        assert second == first | {'display_name': 'New name', 'role': 'admin'}
        accounts.add_session(conn, service.token_hash(raw), first['user_id'], datetime.now(UTC) + timedelta(days=1))
        assert accounts.session_user(conn, raw) is None
        assert accounts.session_user(conn, service.token_hash(raw))['role'] == 'admin'
        # An expired row has an earlier creation date to satisfy the schema's expiry constraint.
        expired = service.token_hash(token_urlsafe(32))
        conn.execute(insert(sessions).values(token_hash=expired, user_id=first['user_id'],
            created_at=datetime.now(UTC) - timedelta(days=2), expires_at=datetime.now(UTC) - timedelta(days=1)))
        assert accounts.session_user(conn, expired) is None
        accounts.remove_session(conn, service.token_hash(raw))
        assert accounts.session_user(conn, service.token_hash(raw)) is None
        conn.execute(delete(users).where(users.c.user_id == first['user_id']))
        assert conn.execute(select(sessions)).first() is None


@pytest.mark.parametrize('provider', ['google', 'discord'])
def test_oauth_state_has_ttl_browser_binding_and_single_atomic_consumer(provider):
    if os.getenv('TEST_REDIS') != '1':
        pytest.skip('Set TEST_REDIS=1')
    state, binding = token_urlsafe(32), service.token_hash(token_urlsafe(32))
    try:
        oauth_state.save(state, binding, 'nonce', 'verifier', provider=provider)
        with oauth_state._client() as client:
            assert 0 < client.ttl(oauth_state._key(state, provider)) <= 300
        other = 'discord' if provider == 'google' else 'google'
        assert oauth_state.consume(state, binding, provider=other) is None
        assert oauth_state.consume(state, 'wrong-browser', provider=provider) is None
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: oauth_state.consume(state, binding, provider=provider), range(4)))
        assert sum(result is not None for result in results) == 1
        assert oauth_state.consume(state, binding, provider=provider) is None
        oauth_state.save(state, binding, 'nonce', 'verifier', provider=provider)
        with oauth_state._client() as client:
            client.pexpire(oauth_state._key(state, provider), 0)
        assert oauth_state.consume(state, binding, provider=provider) is None
    finally:
        with oauth_state._client() as client:
            client.delete(oauth_state._key(state, provider))


def test_simultaneous_logins_create_one_account(database):
    profile = {'provider_user_id': uuid4().hex, 'display_name': 'Concurrent', 'avatar_url': None}
    def login(_):
        with database.begin() as conn:
            return accounts.upsert_user(conn, "google", profile)['user_id']
    with ThreadPoolExecutor(max_workers=4) as pool:
        ids = list(pool.map(login, range(8)))
    assert len(set(ids)) == 1
    with database.connect() as conn:
        assert len(conn.execute(select(users)).all()) == 1


def test_real_storage_login_reload_logout(database, monkeypatch):
    if os.getenv('TEST_REDIS') != '1':
        pytest.skip('Set TEST_REDIS=1')
    from urllib.parse import parse_qs, urlsplit
    monkeypatch.setattr(service.settings, 'google_client_id', 'fake-client')
    monkeypatch.setattr(service.settings, 'google_client_secret', SecretStr('fake-secret'))
    # Use signed JWT / real Authlib exchange via the same HTTP-only fixture as unit tests.
    import httpx2
    from joserfc import jwt
    from joserfc.jwk import RSAKey
    from app.services import google_oauth as google
    key = RSAKey.generate_key(2048, parameters={'kid': 'integration'})
    nonce = ['']
    original_oauth, original_client = google.OAuth2Client, google.Client
    def respond(request):
        if str(request.url) == google.TOKEN_URL:
            now = int(datetime.now(UTC).timestamp())
            token = jwt.encode({'alg': 'RS256', 'kid': 'integration'}, {'iss': 'https://accounts.google.com',
                'aud': 'fake-client', 'sub': 'integration-user', 'nonce': nonce[0], 'iat': now, 'exp': now + 600,
                'name': 'Integration Ashen', 'email': 'never-persist@example.test', 'role': 'admin'}, key)
            return httpx2.Response(200, json={'access_token': 'fake-access', 'token_type': 'Bearer', 'id_token': token})
        assert str(request.url) == google.JWKS_URL
        return httpx2.Response(200, json={'keys': [key.as_dict(private=False)]})
    transport = httpx2.MockTransport(respond)
    monkeypatch.setattr(google, 'OAuth2Client', lambda **kw: original_oauth(transport=transport, **kw))
    monkeypatch.setattr(google, 'Client', lambda **kw: original_client(transport=transport, **kw))
    app = FastAPI()
    app.include_router(auth.router, prefix='/api')
    app.dependency_overrides[auth.get_auth_engine] = lambda: database
    with TestClient(app, base_url='http://localhost:25173', follow_redirects=False) as client:
        start = client.get('/api/auth/google/login')
        query = parse_qs(urlsplit(start.headers['location']).query)
        nonce[0] = query['nonce'][0]
        callback = client.get('/api/auth/google/callback', params={'state': query['state'][0], 'code': 'fake-code'})
        assert callback.headers['location'] == 'http://localhost:25173/'
        raw = client.cookies.get('ashen_session')
        with database.connect() as conn:
            assert conn.execute(select(sessions.c.token_hash)).scalar_one() == service.token_hash(raw)
            row = conn.execute(select(users)).mappings().one()
            assert row['role'] == 'user' and 'email' not in row
        for _ in range(2):
            me = client.get('/api/auth/me')
            assert me.status_code == 200 and me.json()['user']['display_name'] == 'Integration Ashen'
        assert client.post('/api/auth/logout', headers={'Origin': 'http://localhost:25173',
            'X-CSRF-Token': me.json()['csrf_token']}).status_code == 204
        assert client.get('/api/auth/me').status_code == 401
        with database.connect() as conn:
            assert conn.execute(select(sessions)).first() is None


@pytest.mark.parametrize('provider', ['google', 'discord'])
def test_callback_write_failure_rolls_back_user_and_session(database, monkeypatch, provider):
    if os.getenv('TEST_REDIS') != '1':
        pytest.skip('Set TEST_REDIS=1')
    from sqlalchemy.exc import SQLAlchemyError
    monkeypatch.setattr(service.settings, 'google_client_id', 'fake-client')
    monkeypatch.setattr(service.settings, 'google_client_secret', SecretStr('fake-secret'))
    monkeypatch.setattr(service.settings, 'discord_client_id', 'fake-client')
    monkeypatch.setattr(service.settings, 'discord_client_secret', SecretStr('fake-secret'))
    monkeypatch.setattr(service.discord_oauth, 'identity_from_code', lambda *args: {
        'provider_user_id': '123', 'display_name': 'Rollback Discord', 'avatar_url': None})
    monkeypatch.setattr(service.google_oauth, 'identity_from_code', lambda *args: {
        'provider_user_id': 'rollback-fixture', 'display_name': 'Rollback', 'avatar_url': None})
    add = accounts.add_session
    def failing_add(*args):
        add(*args)
        raise SQLAlchemyError('test failure after INSERT')
    monkeypatch.setattr(accounts, 'add_session', failing_add)
    app = FastAPI()
    app.include_router(auth.router, prefix='/api')
    app.dependency_overrides[auth.get_auth_engine] = lambda: database
    state, browser = token_urlsafe(32), token_urlsafe(32)
    oauth_state.save(state, service.token_hash(browser), 'nonce', 'verifier', provider=provider)
    with TestClient(app, base_url='http://localhost:25173', follow_redirects=False) as client:
        client.cookies.set('ashen_oauth', browser)
        response = client.get(f'/api/auth/{provider}/callback', params={
            'state': state, 'code': 'code', 'iss': 'https://discord.com'})
        assert response.headers['location'].endswith('auth_error=unavailable')
        assert client.cookies.get('ashen_session') is None
    with database.connect() as conn:
        assert conn.execute(select(users)).first() is None
        assert conn.execute(select(sessions)).first() is None


def test_provider_ids_do_not_link_accounts_and_upsert_preserves_discord_role(database):
    profile = {'provider_user_id': '9007199254740993', 'display_name': 'Same name', 'avatar_url': None}
    with database.begin() as conn:
        google = accounts.upsert_user(conn, 'google', profile)
        discord = accounts.upsert_user(conn, 'discord', profile)
        assert google['user_id'] != discord['user_id'] and discord['role'] == 'user'
        conn.execute(update(users).where(users.c.user_id == discord['user_id']).values(role='admin'))
        changed = accounts.upsert_user(conn, 'discord', profile | {'display_name': 'New name'})
        assert changed['user_id'] == discord['user_id'] and changed['role'] == 'admin'
        assert conn.execute(select(users.c.role).where(users.c.user_id == google['user_id'])).scalar_one() == 'user'


def test_discord_real_storage_http_exchange_rotation_replay_reload_logout(database, monkeypatch):
    if os.getenv('TEST_REDIS') != '1':
        pytest.skip('Set TEST_REDIS=1')
    from urllib.parse import parse_qs, urlsplit
    import httpx2
    from app.services import discord_oauth as discord
    monkeypatch.setattr(service.settings, 'discord_client_id', 'fake-client')
    monkeypatch.setattr(service.settings, 'discord_client_secret', SecretStr('fake-secret'))
    original = discord.OAuth2Client
    challenge = ['']
    requests = []
    def respond(request):
        requests.append(request)
        if str(request.url) == discord.TOKEN_URL:
            from base64 import urlsafe_b64encode
            from hashlib import sha256
            form = parse_qs(request.content.decode())
            computed = urlsafe_b64encode(sha256(form['code_verifier'][0].encode()).digest()).rstrip(b'=').decode()
            assert computed == challenge[0]
            return httpx2.Response(200, json={
                'access_token': 'fake-access', 'refresh_token': 'never-persist', 'token_type': 'Bearer', 'scope': 'identify'})
        assert str(request.url) == discord.USER_URL and request.headers['authorization'] == 'Bearer fake-access'
        return httpx2.Response(200, json={'id': '9007199254740993', 'username': 'Discord fixture',
            'email': 'never-persist@example.test', 'role': 'admin', 'avatar': None})
    transport = httpx2.MockTransport(respond)
    monkeypatch.setattr(discord, 'OAuth2Client', lambda **kw: original(transport=transport, **kw))
    app = FastAPI()
    app.include_router(auth.router, prefix='/api')
    app.dependency_overrides[auth.get_auth_engine] = lambda: database
    with TestClient(app, base_url='http://localhost:25173', follow_redirects=False) as client:
        previous = None
        for _ in range(2):
            start = client.get('/api/auth/discord/login')
            query = parse_qs(urlsplit(start.headers['location']).query)
            challenge[0] = query['code_challenge'][0]
            params = {'state': query['state'][0], 'code': 'fake-code', 'iss': 'https://discord.com'}
            response = client.get('/api/auth/discord/callback', params=params)
            assert response.headers['location'] == 'http://localhost:25173/'
            raw = client.cookies.get('ashen_session')
            with database.connect() as conn:
                assert conn.execute(select(sessions.c.token_hash)).scalar_one() == service.token_hash(raw)
                row = conn.execute(select(users)).mappings().one()
                assert row['provider'] == 'discord' and row['role'] == 'user' and 'email' not in row
            if previous:
                assert raw != previous
                assert service.current_user(database, previous) is None
            previous = raw
            assert client.get('/api/auth/discord/callback', params=params).headers['location'].endswith('auth_error=invalid')
        assert len(requests) == 4
        for _ in range(2):
            me = client.get('/api/auth/me')
            assert me.status_code == 200 and me.json()['user']['display_name'] == 'Discord fixture'
        assert client.post('/api/auth/logout', headers={'Origin': 'http://localhost:25173',
            'X-CSRF-Token': me.json()['csrf_token']}).status_code == 204
        assert client.get('/api/auth/me').status_code == 401
        with database.connect() as conn:
            assert conn.execute(select(sessions)).first() is None
