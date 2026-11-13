from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.storage.postgres.connection import get_engine

engine = get_engine()


def get_connection():
    try:
        with engine.connect() as connection:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            connection.execute(text("SET LOCAL statement_timeout = '5s'"))
            yield connection
    except SQLAlchemyError as error:
        raise HTTPException(status_code=503, detail="PostgreSQL unavailable") from error
