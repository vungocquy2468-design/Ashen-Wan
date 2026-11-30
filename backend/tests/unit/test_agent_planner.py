from unittest.mock import Mock

import pytest

from app.rag.agent import planner
from app.rag.agent.tools import ToolContext


@pytest.fixture
def calls(monkeypatch):
    """Ghi lại tool planner gọi; mỗi tool trả một bằng chứng giả để kế hoạch không rỗng."""
    recorded = []

    def fake_run_tool(ctx, name, arguments):
        recorded.append((name, arguments))
        ctx.evidence.items[f"{name}-{len(recorded)}"] = {"chunk_id": f"{name}-{len(recorded)}"}
        return {"evidence": [], "related": []}

    monkeypatch.setattr(planner, "run_tool", fake_run_tool)
    monkeypatch.setattr(planner, "get_upgrade_variants", lambda *args: [])
    return recorded


def plan_for(monkeypatch, query, names):
    monkeypatch.setattr(planner, "recognized_names", lambda connection, query: names)
    return planner.make_plan(ToolContext(connection=Mock()), query)


@pytest.mark.parametrize("query,expected", [
    ("Vũ khí Heavy +10 nào mạnh nhất?", ("physical_damage", "+10", "Heavy", "weapons_upgrades")),
    ("Tôi muốn khiên chặn lửa tốt nhất", ("fire_reduction", "+10", "Physical", "shields_upgrades")),
    ("Top 5 weapons with highest bleed at +5", ("bleed_effect", "+5", "Physical", "weapons_upgrades")),
    ("Khiên nào có stability cao nhất?", ("stability", "+10", "Physical", "shields_upgrades")),
])
def test_ranking_reads_stat_level_infusion_and_table_from_the_question(calls, monkeypatch, query, expected):
    plan_for(monkeypatch, query, [])
    name, arguments = calls[0]
    assert name == "rank_variants"
    assert (arguments["stat"], arguments["level"], arguments["infusion"], arguments["table"]) == expected


def test_comparison_looks_up_every_entity_and_its_variant(calls, monkeypatch):
    monkeypatch.setattr(planner, "get_upgrade_variants", lambda connection, names: [
        {"level": "+10", "infusion": "Heavy"}, {"level": "+10", "infusion": "Sharp"}])
    plan = plan_for(monkeypatch, "Claymore Heavy +10 và Lothric Knight Sword Heavy +10 cái nào mạnh hơn?",
                    ["Claymore", "Lothric Knight Sword"])
    assert plan.reason == "multiple_entities"
    # Biến thể của mọi đối tượng trước, rồi mới đến thông tin chung (ít đoạn hơn vì câu đã nêu cấp/infusion).
    assert [(name, arguments["name"]) for name, arguments in calls] == [
        ("get_variant_stats", "Claymore"), ("get_variant_stats", "Lothric Knight Sword"),
        ("get_entity_info", "Claymore"), ("get_entity_info", "Lothric Knight Sword")]
    assert all(arguments.get("infusion", "Heavy") == "Heavy" for _, arguments in calls)
    assert all(arguments["limit"] == planner.VARIANT_INFO_LIMIT for name, arguments in calls if name == "get_entity_info")


def test_simple_question_uses_the_existing_pipeline(calls, monkeypatch):
    assert plan_for(monkeypatch, "Claymore Heavy +10 physical damage?", ["Claymore"]) is None
    assert calls == []


def test_plan_without_evidence_falls_back(monkeypatch):
    monkeypatch.setattr(planner, "run_tool", lambda ctx, name, arguments: {"evidence": []})
    assert plan_for(monkeypatch, "Vũ khí nào mạnh nhất?", []) is None


def test_recognized_names_keeps_short_npc_name_next_to_full_name(monkeypatch):
    # "Karla" khớp đúng; "Cornyx" chỉ là tên ngắn và phải tìm sau khi bỏ Karla khỏi câu.
    monkeypatch.setattr(planner, "find_query_names", lambda connection, query: ["Karla"])
    monkeypatch.setattr(planner, "find_alias_candidates", lambda connection, tokens: [
        {"name": "Cornyx of the Great Swamp", "table_name": "npcs"},
        {"name": "Cornyx's Garb", "table_name": "armor"}] if "cornyx" in tokens else [])
    names = planner.recognized_names(Mock(), "Karla và Cornyx dạy những loại phép nào?")
    assert names == ["Karla", "Cornyx of the Great Swamp"]


def test_combined_evidence_keeps_pipeline_results_after_planner_results():
    plan = planner.Plan("multiple_entities", ["Pharis's Hat", "Leather Armor"])
    plan.evidence.items = {"hat": {"chunk_id": "hat"}, "armor": {"chunk_id": "armor"}}
    pipeline_items = [{"chunk_id": "leather-set"}, {"chunk_id": "hat"}]
    assert [item["chunk_id"] for item in planner.combined_evidence(plan, pipeline_items)] == [
        "hat", "armor", "leather-set"]
    assert planner.combined_evidence(None, pipeline_items) == pipeline_items
