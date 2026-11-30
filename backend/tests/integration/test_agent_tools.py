import os

import pytest
from sqlalchemy import text

from app.rag.agent.tools import ToolContext, run_tool
from app.storage.postgres.connection import get_engine

pytestmark = pytest.mark.skipif(os.getenv("TEST_POSTGRES") != "1", reason="Set TEST_POSTGRES=1")


@pytest.fixture
def ctx():
    engine = get_engine()
    try:
        with engine.connect() as connection:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            yield ToolContext(connection=connection)
    finally:
        engine.dispose()


@pytest.mark.parametrize("name,how,expected", [
    ("Claymore", "exact", "Claymore"),
    ("claymore", "exact", "Claymore"),
    ("Rosaria", "alias", "Rosaria, Mother of Rebirth"),
    ("Claymor", "similar", "Claymore"),
])
def test_resolve_entity_on_real_names(ctx, name, how, expected):
    result = run_tool(ctx, "resolve_entity", {"name": name})
    assert result["how"] == how
    assert expected in {match["name"] for match in result["matches"]}


def test_variant_stats_and_variant_list_use_real_facts(ctx):
    stats = run_tool(ctx, "get_variant_stats", {"name": "claymore", "level": "10", "infusion": "Heavy"})
    assert stats["found"]
    assert all(item["level"] == "+10" and item["infusion"] == "Heavy" for item in stats["evidence"])
    assert "physical_damage: 255" in stats["evidence"][0]["text"]
    assert run_tool(ctx, "get_variant_stats", {"name": "Claymore", "level": "+99", "infusion": "Heavy"})[
        "found"] is False
    variants = run_tool(ctx, "list_variants", {"name": "Claymore"})["variants"]
    assert variants["Heavy"][0] == "+0" and variants["Heavy"][-1] == "+10"


def test_rank_variants_orders_by_stat(ctx):
    result = run_tool(ctx, "rank_variants", {"stat": "physical_damage", "level": "+10", "infusion": "Heavy"})
    damages = [ctx.evidence.items[item["chunk_id"]]["facts"]["physical_damage"] for item in result["evidence"]]
    assert len(damages) == 5
    assert [float(value) for value in damages] == sorted((float(value) for value in damages), reverse=True)


def test_entity_info_and_teachers_return_evidence(ctx):
    karla = run_tool(ctx, "get_entity_info", {"name": "Karla", "aspect": "service"})
    assert karla["found"] and all(item["entity"] == "Karla" for item in karla["evidence"])
    teachers = run_tool(ctx, "find_teachers", {"topic": "pyromancy"})
    assert "Cornyx of the Great Swamp" in {item["entity"] for item in teachers["evidence"]}
