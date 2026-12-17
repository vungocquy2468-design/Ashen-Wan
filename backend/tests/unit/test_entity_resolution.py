import pytest

from app.rag.entity_resolution import expand_query, is_service_query, name_phrase, resolve_entities


def candidates():
    return [{"name": "Rosaria, Mother of Rebirth", "table_name": "npcs"},
            {"name": "Soul of Rosaria", "table_name": "items"},
            {"name": "Rosaria's Fingers", "table_name": "covenants"}]


@pytest.mark.parametrize("query", ["Rosaria giúp người chơi phân bổ gì ấy nhỉ?",
                                   "What services does Rosaria offer?", "rosaria respec?"])
def test_service_question_resolves_short_npc_name(query):
    result = resolve_entities(query, candidates())
    assert [(x.name, x.table_name) for x in result] == [("Rosaria, Mother of Rebirth", "npcs")]
    assert "Rosaria, Mother of Rebirth" in expand_query(query, result[0])


def test_bare_short_name_preserves_ambiguity():
    assert len(resolve_entities("Rosaria", candidates())) == 3


def test_npc_alias_must_be_outside_the_exact_name():
    rows = candidates() + [{"name": "Karla", "table_name": "npcs"}]
    matches = resolve_entities("Karla và Rosaria có dịch vụ gì?", rows)
    assert {m.name for m in matches} == {"Karla", "Rosaria, Mother of Rebirth"}
    matches = resolve_entities("Karla làm gì với Soul of Rosaria?", rows)
    assert [m.name for m in matches] == ["Karla"]


def test_explicit_item_name_is_not_replaced_by_npc():
    result = resolve_entities("Soul of Rosaria giúp làm gì?", candidates())
    assert [(x.name, x.table_name) for x in result] == [("Soul of Rosaria", "items")]


def test_rules_apply_to_other_npc_names():
    rows = [{"name": "Siegward of Catarina", "table_name": "npcs"},
            {"name": "Blacksmith Andre", "table_name": "npcs"}]
    assert resolve_entities("siegward giúp gì?", rows)[0].name == "Siegward of Catarina"
    assert resolve_entities("Andre làm được gì?", rows)[0].name == "Blacksmith Andre"


def test_shared_npc_alias_is_not_silently_picked():
    rows = [{"name": "Alex of North", "table_name": "npcs"},
            {"name": "Alex of South", "table_name": "npcs"}]
    assert len(resolve_entities("Alex giúp gì?", rows)) == 2


@pytest.mark.parametrize("query", ["Rosarian giúp gì?", "mother giúp gì?", "what services are available?"])
def test_generic_words_and_partial_word_matches_do_not_resolve(query):
    assert resolve_entities(query, candidates()) == []


def test_non_npc_alias_alone_does_not_guess_an_entity():
    assert resolve_entities("red giúp gì?", [{"name": "Red Ring", "table_name": "rings"}]) == []


@pytest.mark.parametrize("query", ["phân bổ lại thông số", "What can Andre do?", "Andre giúp gì?"])
def test_service_intent_recognizes_natural_wording(query):
    assert is_service_query(query)


def test_hp_question_is_not_service_intent():
    assert not is_service_query("Blacksmith Andre HP stats")


@pytest.mark.parametrize("query", ["Why was Hawkwood's shield a sign of defeat?",
                                   "Tại sao chiếc khiên của Hawkwood là dấu hiệu thất bại?"])
def test_explicit_entity_kind_disambiguates_related_item(query):
    rows = [{"name": "Hawkwood the Deserter", "table_name": "npcs"},
            {"name": "Hawkwood's Shield", "table_name": "shields"}]
    assert [match.name for match in resolve_entities(query, rows)] == ["Hawkwood's Shield"]


def test_other_words_in_question_are_not_ambiguous_aliases_of_npc():
    rows = [{"name": "Blacksmith Andre", "table_name": "npcs"},
            {"name": "Estus Shard", "table_name": "items"},
            {"name": "Estus Flask", "table_name": "items"}]
    assert [match.name for match in resolve_entities("Vật phẩm nào đưa cho Andre để tăng Estus?", rows)] == ["Blacksmith Andre"]


def test_same_npc_name_in_related_tables_is_one_identity():
    rows = [{"name": "Hawkwood the Deserter", "table_name": table} for table in ("npcs", "enemies", "quests")]
    assert [(match.name, match.table_name) for match in resolve_entities("Hawkwood", rows)] == [("Hawkwood the Deserter", "npcs")]


@pytest.mark.parametrize("query", ["bà Rosaria đổi chỉ số được không?", "Rosaria có tẩy điểm được không?",
                                   "ông Andre ở đâu?"])
def test_vietnamese_person_reference_or_respec_prefers_npc(query):
    rows = candidates() + [{"name": "Blacksmith Andre", "table_name": "npcs"},
                           {"name": "Andre's Hammer", "table_name": "weapons"}]
    result = resolve_entities(query, rows)
    assert len(result) == 1 and result[0].table_name == "npcs"


def test_honorific_must_precede_the_name():
    # "ba" không dấu (số ba) hoặc từ xưng hô không đứng trước tên thì không phải căn cứ.
    assert len(resolve_entities("Rosaria ba lần?", candidates())) == 3


@pytest.mark.parametrize("query,names,expected", [
    ("Coiled Sword dùng ở đâu và có công dụng gì?", ["Coiled Sword Fragment"], ("coiled sword", ("fragment",))),
    ("Coiled Sword Fragment dùng làm gì?", ["Coiled Sword Fragment"], None),
    ("Coiled là gì?", ["Coiled Sword Fragment"], None),
    ("Soul of là gì?", ["Soul of Rosaria"], None),
    ("Ringed Knight lore", ["Ringed Knight Armor", "Ringed Knight Set"], ("ringed knight", ("armor", "set"))),
])
def test_name_phrase_finds_names_missing_from_entity_table(query, names, expected):
    assert name_phrase(query, [{"name": name, "table_name": "items"} for name in names]) == expected
