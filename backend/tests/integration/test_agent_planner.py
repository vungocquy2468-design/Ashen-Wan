import os

import pytest
from sqlalchemy import text

from app.rag.agent.planner import make_plan
from app.rag.agent.tools import ToolContext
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


def entities(plan):
    return {item["entity_name"] for item in plan.evidence.items.values()}


def test_two_npcs_with_full_and_short_name(ctx):
    plan = make_plan(ctx, "Karla và Cornyx dạy những loại phép nào?")
    assert {"Karla", "Cornyx of the Great Swamp"} <= entities(plan)


def test_two_weapon_variants_are_both_looked_up_instead_of_refused(ctx):
    plan = make_plan(ctx, "Claymore Heavy +10 và Lothric Knight Sword Heavy +10 cái nào sát thương cao hơn?")
    variants = {(item["entity_name"], item["level"], item["infusion"]) for item in plan.evidence.items.values()
                if item["level"]}
    assert variants == {("Claymore", "+10", "Heavy"), ("Lothric Knight Sword", "+10", "Heavy")}


def test_multi_step_follows_relation_then_mention_to_boss_location(ctx):
    plan = make_plan(ctx, "Linh hồn boss nào dùng để tạo Moonlight Greatsword và boss đó ở đâu?")
    assert {"Moonlight Greatsword", "Soul of Consumed Oceiros", "Oceiros, The Consumed King"} <= entities(plan)
    boss_sections = {item["section"] for item in plan.evidence.items.values()
                     if item["entity_name"] == "Oceiros, The Consumed King"}
    assert "location" in boss_sections


def test_teacher_then_location(ctx):
    plan = make_plan(ctx, "Ai dạy pyromancy và người đó ở khu vực nào?")
    cornyx = [item for item in plan.evidence.items.values() if item["entity_name"] == "Cornyx of the Great Swamp"]
    assert any(item["section"] == "location" for item in cornyx)


def test_ranking_is_sorted_by_the_asked_stat(ctx):
    plan = make_plan(ctx, "Vũ khí Heavy +10 nào mạnh nhất?")
    damages = [float(item["facts"]["physical_damage"]) for item in plan.evidence.items.values()]
    assert len(damages) == 5 and damages == sorted(damages, reverse=True)
    assert next(iter(plan.evidence.items.values()))["entity_name"] == "Great Mace"


def test_simple_question_is_left_to_the_pipeline(ctx):
    assert make_plan(ctx, "Claymore Heavy +10 physical damage?") is None
