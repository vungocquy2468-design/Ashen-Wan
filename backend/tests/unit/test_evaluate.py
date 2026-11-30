from scripts.evaluate import check_case


def test_correct_entity_but_wrong_upgrade_is_not_a_hit():
    case = {"query": "sword", "expected_entities": ["Sword"], "expected_fields": {"level": "+10"}}
    result = check_case(case, [{"entity_name": "Sword", "level": "+9"}])
    assert result["hit"] is False


def test_fact_can_be_checked_in_existing_semantic_text():
    case = {"query": "sword", "expected_entities": ["Sword"], "expected_facts": {"physical_damage": "190"}}
    assert check_case(case, [{"entity_name": "Sword", "text": "physical_damage: 190 ;"}])["hit"]
    assert not check_case(case, [{"entity_name": "Sword", "text": "physical_damage: 1900 ;"}])["hit"]


def test_nonexistent_variant_requires_empty_results():
    case = {"query": "Sword +99", "expect_empty": True}
    assert check_case(case, [])["hit"]
    assert not check_case(case, [{"entity_name": "Sword"}])["hit"]


def test_multi_entity_case_requires_evidence_for_every_entity():
    case = {"query": "A vs B", "expected_entities": ["A", "B"], "expect_all_entities": True}
    assert check_case(case, [{"entity_name": "A"}, {"entity_name": "B"}])["hit"]
    assert not check_case(case, [{"entity_name": "A"}, {"entity_name": "A"}])["hit"]


def test_one_correct_result_does_not_hide_contaminating_variants():
    case = {"query": "Sword +10", "expected_entities": ["Sword"], "expected_fields": {"level": "+10"}}
    result = check_case(case, [{"entity_name": "Sword", "level": "+10"}, {"entity_name": "Sword", "level": "+9"}])
    assert result["hit"] is False
