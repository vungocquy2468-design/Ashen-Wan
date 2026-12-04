"""Ràng buộc của bảng users/sessions: database tự chặn dữ liệu sai, không chỉ dựa vào code Python."""
from datetime import datetime, timedelta, timezone
import os
from uuid import uuid4

import pytest
from sqlalchemy import func, insert, select
from sqlalchemy.exc import IntegrityError

from app.storage.postgres.connection import get_engine
from app.storage.postgres.models import sessions, users

pytestmark = pytest.mark.skipif(os.getenv('TEST_POSTGRES') != '1', reason='Set TEST_POSTGRES=1')


@pytest.fixture
def connection():
    engine = get_engine()
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            yield connection
        finally:
            transaction.rollback()  # Không để lại tài khoản test trong database.
    engine.dispose()


def add_user(connection, **values) -> int:
    row = {'provider': 'discord', 'provider_user_id': uuid4().hex, 'display_name': 'Ashen One', **values}
    return connection.scalar(insert(users).values(**row).returning(users.c.user_id))


def expect_rejected(connection, statement):
    # Savepoint: lỗi ràng buộc chỉ hủy câu lệnh này, transaction của test vẫn dùng tiếp được.
    with pytest.raises(IntegrityError), connection.begin_nested():
        connection.execute(statement)


def test_new_account_is_a_normal_user(connection):
    user_id = add_user(connection)
    assert connection.scalar(select(users.c.role).where(users.c.user_id == user_id)) == 'user'


def test_database_rejects_unknown_role_provider_and_blank_name(connection):
    base = {'provider': 'google', 'provider_user_id': uuid4().hex, 'display_name': 'Ashen One'}
    expect_rejected(connection, insert(users).values(**base, role='owner'))
    expect_rejected(connection, insert(users).values(**{**base, 'provider': 'facebook'}))
    expect_rejected(connection, insert(users).values(**{**base, 'display_name': '   '}))


def test_same_provider_account_cannot_be_created_twice(connection):
    account = uuid4().hex
    add_user(connection, provider_user_id=account)
    expect_rejected(connection, insert(users).values(provider='discord', provider_user_id=account, display_name='Clone'))
    # Cùng mã nhưng khác nhà cung cấp là hai người khác nhau.
    add_user(connection, provider='google', provider_user_id=account)


def test_sessions_store_only_a_hash_and_follow_the_account(connection):
    user_id = add_user(connection)
    expires = datetime.now(timezone.utc) + timedelta(days=30)
    expect_rejected(connection, insert(sessions).values(token_hash='plain-token', user_id=user_id, expires_at=expires))
    connection.execute(insert(sessions).values(token_hash='a' * 64, user_id=user_id, expires_at=expires))
    connection.execute(users.delete().where(users.c.user_id == user_id))
    assert connection.scalar(select(func.count()).select_from(sessions).where(sessions.c.user_id == user_id)) == 0
