import asyncio
import os

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.ingest.pipeline import ingest
from app.storage.postgres.connection import check_connection, get_engine
from app.storage.postgres.models import chunks, entities, facts
from app.storage.postgres.repositories import get_counts, upsert_rows

pytestmark = pytest.mark.skipif(os.getenv("TEST_POSTGRES") != "1", reason="Set TEST_POSTGRES=1 for local PostgreSQL tests")


@pytest.fixture
def engine():
    value = get_engine()
    yield value
    value.dispose()


def test_connection_check_with_default_event_loop():
    asyncio.run(check_connection())


def test_upsert_preserves_json_and_does_not_duplicate(engine):
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            row = {"table_name": "test", "entity_id": "test-upsert", "name": "first", "chunk_count": 0,
                   "parent_table": None, "parent_entity_id": None, "canonical_table": None,
                   "canonical_entity_id": None, "metadata": {}}
            upsert_rows(connection, entities, [row])
            upsert_rows(connection, entities, [{**row, "name": "updated"}])
            raw = {"damage": "N/A", "note": "", "scaling": "E", "level": "+10", "zero": "0"}
            upsert_rows(connection, facts, [{"table_name": "test", "entity_id": "test-upsert", "data": raw}])
            assert connection.execute(select(entities.c.name).where(entities.c.entity_id == "test-upsert")).scalars().all() == ["updated"]
            assert connection.scalar(select(facts.c.data).where(facts.c.entity_id == "test-upsert")) == raw
        finally:
            transaction.rollback()


def test_foreign_key_rejects_missing_entity(engine):
    with engine.begin() as connection:
        with pytest.raises(IntegrityError):
            with connection.begin_nested():
                upsert_rows(connection, chunks, [{
                    "chunk_id": "test-orphan", "table_name": "missing", "entity_id": "missing",
                    "section": "lore", "context_group_id": "test", "text": "test",
                    "source_url": "", "token_count": 1, "metadata": {},
                }])


def test_failed_import_rolls_back_every_table(engine, dataset):
    with engine.connect() as connection:
        before = get_counts(connection)
    # Snapshot nhỏ không khớp database thật: kiểm tra cuối phải rollback cả lần nhập.
    with pytest.raises(ValueError, match="row counts differ"):
        ingest(dataset)
    with engine.connect() as connection:
        assert get_counts(connection) == before
        assert connection.scalar(select(entities.c.entity_id).where(entities.c.table_name == "example")) is None
