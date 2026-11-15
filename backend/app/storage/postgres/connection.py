import asyncio

from psycopg import Connection
from sqlalchemy import URL, create_engine

from app.config import settings


def get_engine():
    return create_engine(URL.create(
        "postgresql+psycopg",
        username=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        host=settings.postgres_host,
        port=settings.postgres_port,
        database=settings.postgres_db,
    ), connect_args={"connect_timeout": 5}, pool_pre_ping=True)


def _check_connection() -> None:
    with Connection.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        dbname=settings.postgres_db,
        user=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        connect_timeout=3,
        autocommit=True,
        options="-c statement_timeout=3000",
    ) as connection:
        connection.execute("SELECT 1")


async def check_connection() -> None:
    # Chạy trong thread để tương thích event loop mặc định của Windows.
    await asyncio.to_thread(_check_connection)
