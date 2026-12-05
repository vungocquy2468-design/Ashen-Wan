"""Account management queries; caller owns transactions."""
from sqlalchemy import func, select, update
from sqlalchemy.engine import Connection

from app.storage.postgres.models import users

COLUMNS = (users.c.user_id, users.c.display_name, users.c.provider, users.c.provider_user_id,
           users.c.chat_blocked, users.c.created_at, users.c.last_login_at)
PAGE_SIZE = 20


def list_accounts(connection: Connection, page: int) -> dict:
    total = connection.scalar(select(func.count()).select_from(users))
    rows = connection.execute(select(*COLUMNS).order_by(users.c.created_at.desc(), users.c.user_id.desc())
        .limit(PAGE_SIZE).offset((page - 1) * PAGE_SIZE)).mappings()
    return {'items': [dict(row) for row in rows], 'total': total, 'page': page, 'page_size': PAGE_SIZE}


def get_account(connection: Connection, user_id: int) -> dict | None:
    # FOR UPDATE: giữ hàng cho tới khi transaction cập nhật xong.
    row = connection.execute(select(*COLUMNS).where(users.c.user_id == user_id).with_for_update()).mappings().one_or_none()
    return dict(row) if row else None


def set_chat_access(connection: Connection, user_id: int, blocked: bool) -> dict | None:
    row = connection.execute(update(users).where(users.c.user_id == user_id)
        .values(chat_blocked=blocked).returning(*COLUMNS)).mappings().one_or_none()
    return dict(row) if row else None
