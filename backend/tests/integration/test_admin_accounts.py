"""Real PostgreSQL identity, persistence and pagination; model calls are replaced."""
from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe
from uuid import uuid4
import os
from pathlib import Path
import subprocess
import sys

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import Date, delete, func, insert, select, update

from app.api.dependencies import get_auth_engine, get_connection
from app.api.routes import chat
from app.api.schemas.chat import ChatResponse
from app.main import app
from app.services import auth_service, admin_accounts
from app.storage.postgres import accounts
from app.storage.postgres.connection import get_engine
from app.storage.postgres.models import admin_actions, chat_usage, metadata, sessions, users
from app.storage.qdrant.client import get_client


@pytest.fixture
def database():
    if os.getenv('TEST_POSTGRES') != '1':
        pytest.skip('Set TEST_POSTGRES=1')
    engine = get_engine()
    schema = 'admin_test_' + uuid4().hex
    with engine.begin() as connection:
        connection.exec_driver_sql(f'CREATE SCHEMA {schema}')
    isolated = engine.execution_options(schema_translate_map={None: schema})
    try:
        metadata.create_all(isolated, tables=[users, sessions, admin_actions, chat_usage])
        yield isolated
    finally:
        with engine.begin() as connection:
            connection.exec_driver_sql(f'DROP SCHEMA {schema} CASCADE')
        engine.dispose()


def test_live_sessions_block_unblock_login_preserves_flag_and_admins_cannot_be_blocked(database, monkeypatch):
    monkeypatch.setattr(auth_service.settings, 'admin_discord_ids', '9007199254740993')
    raw_admin, raw_user = token_urlsafe(32), token_urlsafe(32)
    profile = dict(provider_user_id='ordinary', display_name='Lữ khách', avatar_url=None)
    with database.begin() as conn:
        admin = accounts.upsert_user(conn, 'discord', profile | {'provider_user_id': '9007199254740993'})
        user = accounts.upsert_user(conn, 'google', profile)
        for raw, row in ((raw_admin, admin), (raw_user, user)):
            accounts.add_session(conn, auth_service.token_hash(raw), row['user_id'], datetime.now(UTC) + timedelta(hours=1))
    calls = []
    def answer(*args, **kwargs):
        calls.append(1)
        return ChatResponse(answer='Fixture only', sources=[], insufficient_evidence=True, mode='agentic', warnings=[])
    monkeypatch.setattr(chat, 'answer_question', answer)
    app.dependency_overrides[get_auth_engine] = lambda: database
    app.dependency_overrides[get_connection] = lambda: None
    app.dependency_overrides[get_client] = lambda: None
    try:
        with TestClient(app) as client:
            assert client.get('/api/admin/accounts').status_code == 401
            assert client.post('/api/chat', json={'query': 'x'}).status_code == 401
            client.cookies.set('ashen_session', raw_user)
            assert client.get('/api/admin/accounts').status_code == 403
            client.cookies.set('ashen_session', raw_admin)
            client.headers.update({'Origin': auth_service.settings.auth_public_origin,
                                   'X-CSRF-Token': auth_service.csrf_token(raw_admin)})
            listing = client.get('/api/admin/accounts').json()
            assert listing['total'] == 2 and listing['items'][0]['provider'] == 'google'
            assert 'provider_user_id' not in str(listing) and 'token_hash' not in str(listing)
            path = f"/api/admin/accounts/{user['user_id']}/chat-access"
            for _ in range(2):
                assert client.put(path, json={'chat_blocked': True, 'reason': 'Spam'}).json()['chat_blocked'] is True
            with database.begin() as conn:
                assert accounts.upsert_user(conn, 'google', profile)['chat_blocked'] is True
            client.cookies.set('ashen_session', raw_user)
            assert client.get('/api/auth/me').json()['user']['chat_blocked'] is True
            assert client.post('/api/chat', json={'query': 'x'}).status_code == 403
            assert not calls
            client.cookies.set('ashen_session', raw_admin)
            assert client.put(path, json={'chat_blocked': False}).status_code == 200
            client.cookies.set('ashen_session', raw_user)
            assert client.post('/api/chat', json={'query': 'x'}).status_code == 200
            assert calls == [1]
            client.cookies.set('ashen_session', raw_admin)
            own = f"/api/admin/accounts/{admin['user_id']}/chat-access"
            assert client.put(own, json={'chat_blocked': True}).status_code == 409
            assert client.post('/api/chat', json={'query': 'x'}).status_code == 200
            # Admin đã bị khóa trước khi có chặn này vẫn tự mở được.
            with database.begin() as conn:
                conn.execute(update(users).where(users.c.user_id == admin['user_id']).values(chat_blocked=True))
            assert client.post('/api/chat', json={'query': 'x'}).status_code == 403
            assert client.get('/api/admin/accounts').status_code == 200
            assert client.put(own, json={'chat_blocked': False}).json()['chat_blocked'] is False
            # Chỉ thay đổi thật mới vào log: khóa (lặp hai lần = một dòng), mở user, mở admin.
            log = client.get('/api/admin/actions').json()
            assert [(row['action'], row['target_name'], row['reason']) for row in log['items']] == [
                ('unblock_chat', 'Lữ khách', None), ('unblock_chat', 'Lữ khách', None), ('block_chat', 'Lữ khách', 'Spam')]
            assert log['total'] == 3 and {row['admin_name'] for row in log['items']} == {'Lữ khách'}
            # 3 câu chat thành công + 1 câu admin bị chặn trước khi đếm.
            listing = {row['user_id']: row for row in client.get('/api/admin/accounts').json()['items']}
            assert listing[str(user['user_id'])]['questions_today'] == 1
            assert listing[str(admin['user_id'])]['questions_7d'] == 1
            monkeypatch.setattr(auth_service.settings, 'admin_discord_ids', '')
            assert client.get('/api/admin/accounts').status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_pagination_uses_stable_order_and_effective_roles(database, monkeypatch):
    monkeypatch.setattr(auth_service.settings, 'admin_discord_ids', '9007199254740993')
    with database.begin() as conn:
        for number in range(21):
            conn.execute(insert(users).values(provider='google', provider_user_id=str(number),
                display_name=f'Ashen {number}'))
    first = admin_accounts.list_accounts(database, 1)
    second = admin_accounts.list_accounts(database, 2)
    assert first['total'] == second['total'] == 21
    assert len(first['items']) == 20 and len(second['items']) == 1
    ids = [int(row['user_id']) for row in first['items'] + second['items']]
    assert ids == sorted(ids, reverse=True) and len(set(ids)) == 21
    assert all(row['role'] == 'user' and not row['chat_blocked'] for row in first['items'])
    assert admin_accounts.list_accounts(database, 3)['items'] == []
    with pytest.raises(admin_accounts.AccountNotFound):
        admin_accounts.set_chat_access(database, 1, 999999, True)


def test_usage_window_filters_and_deleted_accounts_keep_log(database):
    with database.begin() as conn:
        first = accounts.upsert_user(conn, 'google', dict(provider_user_id='a', display_name='Ashen 100%', avatar_url=None))
        second = accounts.upsert_user(conn, 'discord', dict(provider_user_id='b', display_name='Hollow', avatar_url=None))
        today = conn.execute(select(func.timezone('Asia/Ho_Chi_Minh', func.now()).cast(Date))).scalar_one()
        conn.execute(insert(chat_usage), [
            dict(user_id=first['user_id'], day=today, questions=2),
            dict(user_id=first['user_id'], day=today - timedelta(days=6), questions=5),
            dict(user_id=first['user_id'], day=today - timedelta(days=7), questions=50)])
    for _ in range(3):
        admin_accounts.count_question(database, int(first['user_id']))
    rows = {row['display_name']: row for row in admin_accounts.list_accounts(database, 1)['items']}
    assert (rows['Ashen 100%']['questions_today'], rows['Ashen 100%']['questions_7d']) == (5, 10)
    assert (rows['Hollow']['questions_today'], rows['Hollow']['questions_7d']) == (0, 0)
    admin_accounts.set_chat_access(database, int(second['user_id']), int(first['user_id']), True, 'Thử')
    names = lambda **kw: [row['display_name'] for row in admin_accounts.list_accounts(database, 1, **kw)['items']]
    assert names(query='100%') == ['Ashen 100%'] and names(query='_') == [] and names(query='hOLL') == ['Hollow']
    assert names(provider='discord') == ['Hollow'] and names(blocked=True) == ['Ashen 100%']
    assert admin_accounts.list_accounts(database, 1, blocked=False)['total'] == 1
    with database.begin() as conn:
        conn.execute(delete(users).where(users.c.user_id == second['user_id']))
        assert conn.scalar(select(func.count()).select_from(chat_usage)) == 3
    entry, = admin_accounts.list_actions(database, 1)['items']
    assert (entry['admin_name'], entry['target_name'], entry['reason']) == (None, 'Ashen 100%', 'Thử')
    with database.begin() as conn:
        conn.execute(delete(users).where(users.c.user_id == first['user_id']))
        assert conn.scalar(select(func.count()).select_from(chat_usage)) == 0
    assert admin_accounts.list_actions(database, 1)['items'][0]['target_name'] is None


def test_migration_round_trip_preserves_accounts_and_sessions():
    if os.getenv('TEST_POSTGRES') != '1':
        pytest.skip('Set TEST_POSTGRES=1')
    engine = get_engine()
    schema = 'admin_migration_' + uuid4().hex
    with engine.begin() as conn:
        conn.exec_driver_sql(f'CREATE SCHEMA {schema}')
    env = os.environ | {'PGOPTIONS': f'-c search_path={schema}'}
    def migrate(action, revision):
        result = subprocess.run([sys.executable, '-m', 'alembic', action, revision],
            cwd=Path(__file__).resolve().parents[2], env=env, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
    try:
        migrate('upgrade', 'e3a7d5c2f108')
        with engine.begin() as conn:
            conn.exec_driver_sql(f"SET LOCAL search_path TO {schema}")
            conn.exec_driver_sql("INSERT INTO users (provider, provider_user_id, display_name) VALUES ('google', 'fixture', 'Ashen')")
            conn.exec_driver_sql("INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (repeat('a',64), 1, now() + interval '1 day')")
        def columns(table):
            with engine.connect() as conn:
                return {row[0] for row in conn.exec_driver_sql(
                    "SELECT column_name FROM information_schema.columns WHERE table_schema = %s AND table_name = %s",
                    (schema, table))}
        for action, revision in [('upgrade', 'head'), ('downgrade', 'e3a7d5c2f108'), ('upgrade', 'head')]:
            migrate(action, revision)
        assert 'role' not in columns('users') and columns('chat_usage') == {'user_id', 'day', 'questions'}
        migrate('downgrade', 'b6d9a2f83104')
        assert 'role' in columns('users') and not columns('admin_actions') and not columns('chat_usage')
        migrate('upgrade', 'head')
        with engine.connect() as conn:
            conn.exec_driver_sql(f"SET LOCAL search_path TO {schema}")
            assert conn.exec_driver_sql('SELECT chat_blocked FROM users').scalar_one() is False
            assert conn.exec_driver_sql('SELECT count(*) FROM sessions').scalar_one() == 1
            assert conn.exec_driver_sql('SELECT version_num FROM alembic_version').scalar_one() == 'd4f8a1c6e295'
    finally:
        with engine.begin() as conn:
            conn.exec_driver_sql(f'DROP SCHEMA {schema} CASCADE')
        engine.dispose()
