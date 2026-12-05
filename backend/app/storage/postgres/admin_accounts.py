"""Account management queries; caller owns transactions."""
from typing import Literal

from sqlalchemy import Date, cast, func, insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import Connection

from app.storage.postgres.models import admin_actions, chat_usage, users

COLUMNS = (users.c.user_id, users.c.display_name, users.c.provider, users.c.provider_user_id,
           users.c.chat_blocked, users.c.created_at, users.c.last_login_at)
PAGE_SIZE = 20
# Người dùng ở Việt Nam: "hôm nay" tính theo giờ Việt Nam, không theo UTC của server.
USAGE_TIMEZONE = 'Asia/Ho_Chi_Minh'
USAGE_DAYS = 7


def _today():
    return cast(func.timezone(USAGE_TIMEZONE, func.now()), Date)


def list_accounts(connection: Connection, page: int, query: str | None = None,
                  provider: Literal['google', 'discord'] | None = None,
                  blocked: bool | None = None) -> dict:
    filters = []
    if query:
        filters.append(users.c.display_name.icontains(query, autoescape=True))
    if provider:
        filters.append(users.c.provider == provider)
    if blocked is not None:
        filters.append(users.c.chat_blocked == blocked)
    usage = (select(chat_usage.c.user_id,
                    func.sum(chat_usage.c.questions).filter(chat_usage.c.day == _today()).label('questions_today'),
                    func.sum(chat_usage.c.questions).label('questions_7d'))
             .where(chat_usage.c.day > _today() - USAGE_DAYS).group_by(chat_usage.c.user_id).subquery())
    total = connection.scalar(select(func.count()).select_from(users).where(*filters))
    rows = connection.execute(
        select(*COLUMNS, func.coalesce(usage.c.questions_today, 0).label('questions_today'),
               func.coalesce(usage.c.questions_7d, 0).label('questions_7d'))
        .outerjoin(usage, usage.c.user_id == users.c.user_id).where(*filters)
        .order_by(users.c.created_at.desc(), users.c.user_id.desc())
        .limit(PAGE_SIZE).offset((page - 1) * PAGE_SIZE)).mappings()
    return {'items': [dict(row) for row in rows], 'total': total, 'page': page, 'page_size': PAGE_SIZE}


def get_account(connection: Connection, user_id: int) -> dict | None:
    # FOR UPDATE: giữ hàng cho tới khi transaction cập nhật và ghi log xong.
    row = connection.execute(select(*COLUMNS).where(users.c.user_id == user_id).with_for_update()).mappings().one_or_none()
    return dict(row) if row else None


def set_chat_access(connection: Connection, user_id: int, blocked: bool) -> dict | None:
    row = connection.execute(update(users).where(users.c.user_id == user_id)
        .values(chat_blocked=blocked).returning(*COLUMNS)).mappings().one_or_none()
    return dict(row) if row else None


def usage_for(connection: Connection, user_id: int) -> dict:
    row = connection.execute(select(
        func.coalesce(func.sum(chat_usage.c.questions).filter(chat_usage.c.day == _today()), 0).label('questions_today'),
        func.coalesce(func.sum(chat_usage.c.questions), 0).label('questions_7d'))
        .where(chat_usage.c.user_id == user_id, chat_usage.c.day > _today() - USAGE_DAYS)).mappings().one()
    return dict(row)


def add_action(connection: Connection, admin_user_id: int, target_user_id: int, blocked: bool,
               reason: str | None) -> None:
    connection.execute(insert(admin_actions).values(
        admin_user_id=admin_user_id, target_user_id=target_user_id,
        action='block_chat' if blocked else 'unblock_chat', reason=reason))


def list_actions(connection: Connection, page: int) -> dict:
    admin, target = users.alias('admin'), users.alias('target')
    total = connection.scalar(select(func.count()).select_from(admin_actions))
    rows = connection.execute(
        select(admin_actions.c.action_id, admin_actions.c.action, admin_actions.c.reason, admin_actions.c.created_at,
               admin.c.display_name.label('admin_name'), target.c.display_name.label('target_name'))
        .outerjoin(admin, admin.c.user_id == admin_actions.c.admin_user_id)
        .outerjoin(target, target.c.user_id == admin_actions.c.target_user_id)
        .order_by(admin_actions.c.created_at.desc(), admin_actions.c.action_id.desc())
        .limit(PAGE_SIZE).offset((page - 1) * PAGE_SIZE)).mappings()
    return {'items': [dict(row) for row in rows], 'total': total, 'page': page, 'page_size': PAGE_SIZE}


def count_question(connection: Connection, user_id: int) -> None:
    statement = pg_insert(chat_usage).values(user_id=user_id, day=_today(), questions=1)
    connection.execute(statement.on_conflict_do_update(
        index_elements=[chat_usage.c.user_id, chat_usage.c.day],
        set_={'questions': chat_usage.c.questions + 1}))
