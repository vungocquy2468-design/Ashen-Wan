import os

import pytest
from sqlalchemy import text

from app.rag import evidence as evidence_module
from app.rag.evidence import gather_evidence
from app.rag.retriever import retrieve
from app.storage.postgres.connection import get_engine

pytestmark = pytest.mark.skipif(os.getenv("TEST_POSTGRES") != "1", reason="Set TEST_POSTGRES=1")


@pytest.fixture
def connection():
    engine = get_engine()
    try:
        with engine.connect() as value:
            value.execute(text("SET TRANSACTION READ ONLY"))
            yield value
    finally:
        engine.dispose()


COMPARISON = "Claymore Heavy +10 và Lothric Knight Sword Heavy +10 cái nào mạnh hơn?"


def gather(connection, query, agentic=True):
    return gather_evidence(connection, None, query, retrieve(connection, None, query), agentic=agentic)


def test_comparison_gets_both_variants_and_a_stat_row_for_each(connection):
    gathered = gather(connection, COMPARISON)
    assert gathered.agentic and gathered.steps
    rows = {(row["entity"], row["level"], row["infusion"]): row for row in gathered.stats.values()}
    assert rows[("Claymore", "+10", "Heavy")]["attributes"]["Physical"] == "255"
    assert ("Lothric Knight Sword", "+10", "Heavy") in rows
    assert all(row["source_url"].startswith("https://") for row in rows.values())


def test_simple_question_keeps_pipeline_and_still_gets_stats(connection):
    gathered = gather(connection, "Claymore Heavy +10 physical damage?")
    assert not gathered.agentic
    assert [(row["entity"], row["level"]) for row in gathered.stats.values()] == [("Claymore", "+10")]


def test_flag_off_never_runs_planner(connection):
    assert not gather(connection, COMPARISON, agentic=False).agentic


def test_planner_error_falls_back_to_pipeline_and_connection_still_works(connection, monkeypatch):
    def broken(ctx, query):
        ctx.connection.execute(text("SELECT * FROM missing_table"))

    monkeypatch.setattr(evidence_module, "make_plan", broken)
    query = COMPARISON
    pipeline = retrieve(connection, None, query)
    gathered = gather_evidence(connection, None, query, pipeline, agentic=True)
    assert not gathered.agentic
    assert [item["chunk_id"] for item in gathered.items] == [item["chunk_id"] for item in pipeline["items"]]
    assert connection.execute(text("SELECT 1")).scalar() == 1  # Savepoint đã rollback, transaction còn dùng được.
