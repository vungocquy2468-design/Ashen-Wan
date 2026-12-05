from contextlib import contextmanager
from urllib.parse import parse_qs, urlsplit

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.api.routes import auth
from app.services import auth_service as service


@pytest.fixture
def browser(monkeypatch):
    monkeypatch.setattr(service.settings, "discord_client_id", "fake-discord")
    monkeypatch.setattr(service.settings, "discord_client_secret", SecretStr("fake-secret"))
    monkeypatch.setattr(service.settings, "google_client_id", "fake-client")
    monkeypatch.setattr(service.settings, "google_client_secret", SecretStr("fake-secret"))
    flows, sessions, accounts = {}, {}, {}
    db_open = [False]

    def save(state, binding, nonce, verifier, *, provider="google"):
        flows[state] = {"browser_hash": binding, "nonce": nonce, "verifier": verifier, "provider": provider}

    def consume(state, binding, *, provider="google"):
        flow = flows.get(state)
        return flows.pop(state) if flow and flow["browser_hash"] == binding and flow["provider"] == provider else None

    def identity(code, nonce, verifier):
        assert not db_open[0], "Database must not be held during Google HTTP calls"
        return {"provider_user_id": "123", "display_name": "Ashen One", "avatar_url": None}

    def upsert(connection, provider, profile):
        accounts.setdefault(profile["provider_user_id"], {"user_id": 1, "role": "user", "chat_blocked": False})
        accounts[profile["provider_user_id"]].update(display_name=profile["display_name"], avatar_url=None)
        return accounts[profile["provider_user_id"]]

    @contextmanager
    def connection():
        db_open[0] = True
        try:
            yield None
        finally:
            db_open[0] = False

    class Engine:
        begin = staticmethod(connection)
        connect = staticmethod(connection)

    monkeypatch.setattr(service.oauth_state, "save", save)
    monkeypatch.setattr(service.oauth_state, "consume", consume)
    monkeypatch.setattr(service.google_oauth, "identity_from_code", identity)
    def discord_identity(*args):
        assert not db_open[0], "Database must not be held during Discord HTTP calls"
        return {"provider_user_id": "456", "display_name": "Discord Ashen", "avatar_url": None}

    monkeypatch.setattr(service.discord_oauth, "identity_from_code", discord_identity)
    monkeypatch.setattr(service.accounts, "upsert_user", upsert)
    monkeypatch.setattr(service.accounts, "add_session", lambda conn, digest, uid, expires: sessions.update({digest: uid}))
    monkeypatch.setattr(service.accounts, "remove_session", lambda conn, digest: sessions.pop(digest, None))
    monkeypatch.setattr(service.accounts, "session_user", lambda conn, digest:
                        next(iter(accounts.values())).copy()
                        if digest in sessions else None)
    app = FastAPI()
    app.include_router(auth.router, prefix="/api")
    app.dependency_overrides[auth.get_auth_engine] = Engine
    with TestClient(app, base_url="http://localhost:25173", follow_redirects=False) as client:
        yield client, sessions, flows


def login(client):
    response = client.get("/api/auth/google/login")
    assert response.status_code == 303
    return parse_qs(urlsplit(response.headers["location"]).query)["state"][0]


def test_login_callback_me_logout_and_session_hash(browser):
    client, sessions, _ = browser
    assert client.get("/api/auth/me").status_code == 401
    state = login(client)
    response = client.get("/api/auth/google/callback", params={"state": state, "code": "fake-code"})
    assert response.status_code == 303 and response.headers["location"] == "http://localhost:25173/"
    raw = client.cookies.get("ashen_session")
    assert raw and raw not in sessions and service.token_hash(raw) in sessions
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie and "Domain=" not in cookie
    assert client.cookies.get("ashen_oauth") is None
    me = client.get("/api/auth/me")
    assert me.headers["cache-control"] == "no-store"
    assert me.json()["user"] == {"user_id": "1", "display_name": "Ashen One", "avatar_url": None, "role": "user", "chat_blocked": False}
    headers = {"Origin": "http://localhost:25173", "X-CSRF-Token": me.json()["csrf_token"]}
    assert client.post("/api/auth/logout", headers=headers).status_code == 204
    assert not sessions and client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/logout", headers=headers).status_code == 204


@pytest.mark.parametrize("params", [{"state": "wrong", "code": "code"}, {"code": "code"},
    {"state": "x" * 43}, {"state": "x" * 10000, "code": "code"}])
def test_invalid_callback_never_creates_session(browser, params):
    client, sessions, _ = browser
    response = client.get("/api/auth/google/callback", params=params)
    assert response.status_code == 303 and "auth_error=" in response.headers["location"]
    assert not sessions and client.cookies.get("ashen_session") is None


def test_state_bound_to_browser_and_consumed_once(browser):
    client, sessions, flows = browser
    state = login(client)
    cookie = client.cookies.get("ashen_oauth")
    client.cookies.clear()
    response = client.get("/api/auth/google/callback", params={"state": state, "code": "code"})
    assert "auth_error=" in response.headers["location"] and state in flows and not sessions
    client.cookies.set("ashen_oauth", cookie, domain="localhost.local", path="/")
    assert "auth_error=" not in client.get("/api/auth/google/callback", params={"state": state, "code": "code"}).headers["location"]
    count = len(sessions)
    assert "auth_error=" in client.get("/api/auth/google/callback", params={"state": state, "code": "code"}).headers["location"]
    assert len(sessions) == count


def test_logout_rejects_cross_origin_and_missing_csrf(browser):
    client, sessions, _ = browser
    state = login(client)
    client.get("/api/auth/google/callback", params={"state": state, "code": "code"})
    assert client.post("/api/auth/logout", headers={"Origin": "https://attacker.example"}).status_code == 403
    assert client.post("/api/auth/logout", headers={"Origin": "http://localhost:25173"}).status_code == 403
    assert sessions


def test_google_cancel_consumes_flow_without_reflecting_provider_details(browser):
    client, sessions, flows = browser
    state = login(client)
    response = client.get("/api/auth/google/callback", params={"state": state, "error": "access_denied",
                                                              "error_description": "private-data"})
    assert response.headers["location"].endswith("auth_error=cancelled")
    assert "private-data" not in response.text + str(response.headers) and state not in flows and not sessions


def test_database_failure_never_sets_session_cookie(browser, monkeypatch):
    client, sessions, _ = browser
    state = login(client)
    monkeypatch.setattr(service.accounts, "upsert_user", lambda *args: (_ for _ in ()).throw(SQLAlchemyError("private-database")))
    response = client.get("/api/auth/google/callback", params={"state": state, "code": "code"})
    assert response.headers["location"].endswith("auth_error=unavailable")
    assert not sessions and client.cookies.get("ashen_session") is None


def test_duplicate_callback_parameters_are_rejected(browser):
    client, sessions, _ = browser
    state = login(client)
    response = client.get("/api/auth/google/callback", params=[("state", state), ("state", state), ("code", "code")])
    assert "auth_error=" in response.headers["location"] and not sessions


def test_login_rotates_old_session_and_config_contains_no_credentials(browser):
    client, sessions, _ = browser
    assert client.get('/api/auth/config').json() == {'google_enabled': True, 'discord_enabled': True, 'guest_enabled': False}
    state = login(client)
    client.get('/api/auth/google/callback', params={'state': state, 'code': 'code'})
    previous = client.cookies.get('ashen_session')
    state = login(client)
    client.get('/api/auth/google/callback', params={'state': state, 'code': 'code'})
    assert client.cookies.get('ashen_session') != previous
    assert service.token_hash(previous) not in sessions and len(sessions) == 1


def test_secure_cookie_uses_host_prefix_without_domain(browser, monkeypatch):
    client, _, _ = browser
    monkeypatch.setattr(service.settings, 'auth_cookie_secure', True)
    response = client.get('/api/auth/google/login')
    cookie = response.headers['set-cookie']
    assert '__Host-ashen_oauth=' in cookie and 'Secure' in cookie and 'HttpOnly' in cookie
    assert 'Path=/' in cookie and 'Domain=' not in cookie


def test_redis_failure_is_closed_and_never_exposes_exception(browser, monkeypatch):
    from redis.exceptions import ConnectionError
    client, sessions, _ = browser
    monkeypatch.setattr(service.oauth_state, 'save', lambda *args, **kw: (_ for _ in ()).throw(ConnectionError('private-redis')))
    response = client.get('/api/auth/google/login')
    assert response.status_code == 503 and 'private' not in response.text
    assert not sessions and 'set-cookie' not in response.headers


def test_non_ascii_csrf_is_rejected_without_server_error(browser):
    client, sessions, _ = browser
    state = login(client)
    client.get('/api/auth/google/callback', params={'state': state, 'code': 'code'})
    response = client.post('/api/auth/logout', headers=[(b'origin', b'http://localhost:25173'), (b'x-csrf-token', b'\xff')])
    assert response.status_code == 403 and sessions


def test_unconfigured_google_is_disabled(browser, monkeypatch):
    client, _, _ = browser
    monkeypatch.setattr(service.settings, 'google_client_secret', SecretStr(''))
    assert client.get('/api/auth/config').json() == {'google_enabled': False, 'discord_enabled': True, 'guest_enabled': False}
    assert client.get('/api/auth/google/login').status_code == 503


def discord_login(client):
    response = client.get('/api/auth/discord/login')
    assert response.status_code == 303
    query = parse_qs(urlsplit(response.headers['location']).query)
    assert query['scope'] == ['identify'] and query['code_challenge_method'] == ['S256']
    return query['state'][0]


def test_discord_login_reload_logout_uses_shared_hashed_session(browser):
    client, sessions, _ = browser
    state = discord_login(client)
    response = client.get('/api/auth/discord/callback', params={
        'state': state, 'code': 'code', 'iss': 'https://discord.com'})
    assert response.headers['location'] == 'http://localhost:25173/'
    raw = client.cookies.get('ashen_session')
    assert raw and raw not in sessions and service.token_hash(raw) in sessions
    assert 'HttpOnly' in response.headers['set-cookie']
    for _ in range(2):
        me = client.get('/api/auth/me')
        assert me.json()['user']['display_name'] == 'Discord Ashen'
    assert client.post('/api/auth/logout', headers={'Origin': 'http://localhost:25173',
        'X-CSRF-Token': me.json()['csrf_token']}).status_code == 204
    assert not sessions and client.get('/api/auth/me').status_code == 401


@pytest.mark.parametrize('issuer', ['', 'https://attacker.test', 'https://discord.com/'])
def test_discord_missing_or_wrong_issuer_never_exchanges_code(browser, monkeypatch, issuer):
    from app.services import discord_oauth
    monkeypatch.setattr(discord_oauth, 'identity_from_code', lambda *args: pytest.fail('Invalid issuer reached token exchange'))
    client, sessions, _ = browser
    state = discord_login(client)
    response = client.get('/api/auth/discord/callback', params={'state': state, 'code': 'code', 'iss': issuer})
    assert response.headers['location'].endswith('auth_error=invalid') and not sessions


def test_google_state_cannot_be_used_in_discord_callback(browser):
    client, sessions, flows = browser
    state = login(client)
    binding = client.cookies.get('ashen_oauth')
    bad = client.get('/api/auth/discord/callback', params={
        'state': state, 'code': 'code', 'iss': 'https://discord.com'})
    assert bad.headers['location'].endswith('auth_error=invalid') and not sessions and state in flows
    client.cookies.set('ashen_oauth', binding, domain='localhost.local', path='/')
    assert client.get('/api/auth/google/callback', params={
        'state': state, 'code': 'code'}).headers['location'] == 'http://localhost:25173/'


def test_discord_failure_preserves_existing_google_session_and_drops_provider_details(browser):
    client, sessions, _ = browser
    state = login(client)
    client.get('/api/auth/google/callback', params={'state': state, 'code': 'code'})
    previous = client.cookies.get('ashen_session')
    state = discord_login(client)
    response = client.get('/api/auth/discord/callback', params={'state': state, 'error': 'access_denied',
        'iss': 'https://discord.com', 'error_description': 'private-secret'})
    assert response.headers['location'].endswith('auth_error=cancelled')
    assert 'private' not in str(response.headers) + response.text
    assert client.cookies.get('ashen_session') == previous and len(sessions) == 1


def test_discord_duplicate_issuer_is_rejected(browser):
    client, sessions, _ = browser
    state = discord_login(client)
    response = client.get('/api/auth/discord/callback', params=[('state', state), ('code', 'code'),
        ('iss', 'https://discord.com'), ('iss', 'https://discord.com')])
    assert response.headers['location'].endswith('auth_error=invalid') and not sessions


def test_unconfigured_discord_does_not_disable_google(browser, monkeypatch):
    client, _, _ = browser
    monkeypatch.setattr(service.settings, 'discord_client_secret', SecretStr(''))
    assert client.get('/api/auth/config').json() == {'google_enabled': True, 'discord_enabled': False, 'guest_enabled': False}
    assert client.get('/api/auth/discord/login').status_code == 503
    assert client.get('/api/auth/google/login').status_code == 303
