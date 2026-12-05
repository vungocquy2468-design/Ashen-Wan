from datetime import UTC, datetime
from unittest.mock import MagicMock, Mock

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.api.dependencies import get_auth_engine, get_current_user
from app.main import app
from app.services import admin_accounts as service
from app.services.auth_service import csrf_token
from app.config import settings

RAW = 'a' * 43
ROW = dict(user_id='9007199254740993', display_name='Ashen', provider='discord', role='admin',
           chat_blocked=False, created_at=datetime.now(UTC), last_login_at=datetime.now(UTC))


@pytest.fixture
def browser(monkeypatch):
    user = {'user_id': '1', 'role': 'admin', 'chat_blocked': False}
    app.dependency_overrides[get_current_user] = lambda: user.copy()
    app.dependency_overrides[get_auth_engine] = lambda: None
    listing = Mock(return_value={'items': [ROW], 'total': 1, 'page': 1, 'page_size': 20})
    saving = Mock(return_value=ROW | {'chat_blocked': True})
    monkeypatch.setattr(service, 'list_accounts', listing)
    monkeypatch.setattr(service, 'set_chat_access', saving)
    with TestClient(app) as client:
        client.cookies.set(settings.auth_session_cookie, RAW)
        client.headers.update({'Origin': settings.auth_public_origin, 'X-CSRF-Token': csrf_token(RAW)})
        yield client, user, listing, saving
    app.dependency_overrides.clear()


def test_admin_list_and_explicit_idempotent_update(browser):
    client, _, listing, saving = browser
    response = client.get('/api/admin/accounts')
    assert response.status_code == 200 and response.json()['items'][0]['user_id'] == ROW['user_id']
    assert response.headers['cache-control'] == 'no-store'
    assert set(response.json()['items'][0]) == set(ROW)
    listing.assert_called_once_with(None, 1)
    for _ in range(2):
        assert client.put('/api/admin/accounts/9007199254740993/chat-access', json={'chat_blocked': True}).status_code == 200
    saving.assert_called_with(None, 9007199254740993, True)


def test_regular_user_cannot_list_or_write(browser):
    client, user, listing, saving = browser
    user['role'] = 'user'
    assert client.get('/api/admin/accounts').status_code == 403
    assert client.put('/api/admin/accounts/1/chat-access', json={'chat_blocked': True}).status_code == 403
    listing.assert_not_called()
    saving.assert_not_called()


@pytest.mark.parametrize('header,value', [('Origin', ''), ('Origin', 'https://evil.test'),
    ('X-CSRF-Token', ''), ('X-CSRF-Token', 'bad')])
def test_write_requires_origin_and_csrf(browser, header, value):
    client, _, _, saving = browser
    client.headers[header] = value
    response = client.put('/api/admin/accounts/1/chat-access', json={'chat_blocked': True})
    assert response.status_code == 403
    saving.assert_not_called()


def test_non_ascii_csrf_is_rejected_without_server_error():
    from fastapi import HTTPException, Request
    from app.api.routes.admin import require_admin_write
    request = Request({'type': 'http', 'headers': [(b'origin', settings.auth_public_origin.encode()),
        (b'cookie', f'{settings.auth_session_cookie}={RAW}'.encode()), (b'x-csrf-token', '雪'.encode())]})
    with pytest.raises(HTTPException) as error:
        require_admin_write(request, {'role': 'admin'})
    assert error.value.status_code == 403


@pytest.mark.parametrize('target,body', [('0', {'chat_blocked': True}), ('-1', {'chat_blocked': True}),
    ('9223372036854775808', {'chat_blocked': True}), ('x', {'chat_blocked': True}),
    ('1', {'chat_blocked': 'true'}), ('1', {'chat_blocked': 1}), ('1', {}),
    ('1', {'chat_blocked': True, 'role': 'admin'})])
def test_invalid_writes_do_not_reach_storage(browser, target, body):
    client, _, _, saving = browser
    assert client.put(f'/api/admin/accounts/{target}/chat-access', json=body).status_code == 422
    saving.assert_not_called()


def test_missing_and_unavailable_are_safe(browser):
    client, _, listing, saving = browser
    saving.side_effect = service.AccountNotFound()
    assert client.put('/api/admin/accounts/1/chat-access', json={'chat_blocked': False}).status_code == 404
    for operation in (listing, saving):
        operation.side_effect = SQLAlchemyError('private database password')
    for response in (client.get('/api/admin/accounts'),
        client.put('/api/admin/accounts/1/chat-access', json={'chat_blocked': False})):
        assert response.status_code == 503 and 'private' not in response.text
        assert response.headers['cache-control'] == 'no-store'


def test_blocked_admin_still_manages_accounts_and_pagination_is_bounded(browser):
    client, user, listing, _ = browser
    user['chat_blocked'] = True
    assert client.get('/api/admin/accounts?page=2').status_code == 200
    listing.assert_called_with(None, 2)
    for page in ('0', '-1', 'x', '2147483648'):
        assert client.get('/api/admin/accounts', params={'page': page}).status_code == 422


def test_admin_target_is_conflict_not_access_loss(browser):
    client, _, _, saving = browser
    saving.side_effect = service.AdminProtected()
    response = client.put('/api/admin/accounts/1/chat-access', json={'chat_blocked': True})
    assert response.status_code == 409 and response.headers['cache-control'] == 'no-store'


@pytest.mark.parametrize('provider,subject,blocked,allowed', [
    ('discord', '42', True, False), ('discord', '42', False, True),
    ('discord', '7', True, True), ('google', '42', True, True)])
def test_service_refuses_only_blocking_effective_admins(monkeypatch, provider, subject, blocked, allowed):
    monkeypatch.setattr(settings, 'admin_discord_ids', '42')
    current = dict(ROW, user_id=1, provider=provider, provider_user_id=subject)
    monkeypatch.setattr(service.store, 'get_account', Mock(return_value=current))
    write = Mock(return_value=current | {'chat_blocked': blocked})
    monkeypatch.setattr(service.store, 'set_chat_access', write)
    engine = MagicMock()
    if allowed:
        assert service.set_chat_access(engine, 1, blocked)['chat_blocked'] is blocked
    else:
        with pytest.raises(service.AdminProtected):
            service.set_chat_access(engine, 1, blocked)
        write.assert_not_called()


def test_service_missing_account_is_not_found(monkeypatch):
    monkeypatch.setattr(service.store, 'get_account', Mock(return_value=None))
    with pytest.raises(service.AccountNotFound):
        service.set_chat_access(MagicMock(), 1, True)
