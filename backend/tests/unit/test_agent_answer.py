import pytest

from app.rag.agent.answer import check_answer
from app.rag.agent.tools import Evidence, FinalAnswer

CLAYMORE = {"chunk_id": "chunk-claymore", "table_name": "weapons_upgrades", "entity_id": "claymore",
            "entity_name": "Claymore", "source_url": "https://example.com/claymore",
            "text": "Entity: Claymore | level: +10 | Content: physical_damage: 255 ; strength_scaling: A"}
LKS = {"chunk_id": "chunk-lks", "table_name": "weapons_upgrades", "entity_id": "lks",
       "entity_name": "Lothric Knight Sword", "source_url": "https://example.com/lks",
       "text": "Entity: Lothric Knight Sword | Content: physical_damage: 190"}
STAT = {"entity": "Claymore", "table": "weapons_upgrades", "level": "+10", "infusion": "Heavy",
        "attributes": {"Physical": "255"}, "source_url": "https://example.com"}


def evidence():
    return Evidence(items={item["chunk_id"]: item for item in (CLAYMORE, LKS)},
                    stats={"weapons_upgrades:claymore": STAT})


def final(answer, *citations, stat_ids=()):
    return FinalAnswer(status="answer", answer=answer, stat_ids=list(stat_ids),
                       citations=[{"chunk_id": chunk_id, "quote": quote} for chunk_id, quote in citations])


def test_quotes_may_join_parts_and_ignore_punctuation():
    checked = check_answer(final("Claymore 255 [1], LKS 190 [2].",
                                 ("chunk-claymore", "physical_damage: 255 ; strength_scaling: A"),
                                 ("chunk-lks", "Physical_Damage 190")), evidence())
    assert checked.dropped == 0 and [item["chunk_id"] for item in checked.sources] == ["chunk-claymore", "chunk-lks"]


def test_quote_from_the_stat_row_is_accepted():
    assert check_answer(final("255 [1].", ("chunk-claymore", "Physical: 255")), evidence()).dropped == 0


def test_inline_translation_stays_with_its_own_verified_quote():
    result = FinalAnswer(status="answer", answer="A [1]. B [2].", citations=[
        {"chunk_id": "chunk-claymore", "quote": "physical_damage: 190", "text_vi": "Sai nguồn"},
        {"chunk_id": "chunk-lks", "quote": "physical_damage: 190", "text_vi": "Sát thương vật lý 190."}])
    checked = check_answer(result, evidence())
    assert checked.dropped == 1 and len(checked.sources) == 1
    assert checked.sources[0]["text_vi"] == "Sát thương vật lý 190."


def test_copying_the_whole_source_is_not_a_translation():
    result = FinalAnswer(status="answer", answer="B [1].", citations=[
        {"chunk_id": "chunk-lks", "quote": "physical_damage: 190", "text_vi": LKS["text"]}])
    checked = check_answer(result, evidence())
    assert checked.sources[0]["text"] == LKS["text"] and "text_vi" not in checked.sources[0]


def test_translations_follow_validated_sources_without_mutating_original_evidence():
    original = evidence()
    result = FinalAnswer.model_validate({
        "status": "answer", "answer": "190 [2], 255 [3].",
        "citations": [{"chunk_id": "chunk-claymore", "quote": "physical_damage: 999"},
                      {"chunk_id": "chunk-lks", "quote": "physical_damage: 190"},
                      {"chunk_id": "chunk-claymore", "quote": "physical_damage: 255"},
                      {"chunk_id": "chunk-lks", "quote": "physical_damage: 190"}],
        "source_translations": [{"chunk_id": "chunk-claymore", "text_vi": "Claymore: sát thương vật lý 255."},
                                {"chunk_id": "chunk-unknown", "text_vi": "Nguồn giả"},
                                {"chunk_id": "chunk-lks", "text_vi": "Lothric Knight Sword: sát thương vật lý 190."}],
    })
    checked = check_answer(result, original)
    assert checked.answer == "190 [1], 255 [2]."
    assert [item["text_vi"] for item in checked.sources] == [
        "Lothric Knight Sword: sát thương vật lý 190.", "Claymore: sát thương vật lý 255."]
    assert [item["text"] for item in checked.sources] == [LKS["text"], CLAYMORE["text"]]
    assert all("text_vi" not in item for item in original.items.values())


def test_translation_cannot_create_a_source_without_a_valid_quote():
    result = FinalAnswer.model_validate({
        "status": "answer", "answer": "999 [1].",
        "citations": [{"chunk_id": "chunk-claymore", "quote": "physical_damage: 999"}],
        "source_translations": [{"chunk_id": "chunk-claymore", "text_vi": "Nội dung dịch"},
                                {"chunk_id": "chunk-lks", "text_vi": "Nguồn chưa trích"}],
    })
    assert check_answer(result, evidence()).sources == []


def test_translation_renders_model_overescaped_quotes_as_plain_text():
    result = FinalAnswer.model_validate({
        "status": "answer", "answer": "255 [1].",
        "citations": [{"chunk_id": "chunk-claymore", "quote": "physical_damage: 255"}],
        "source_translations": [{"chunk_id": "chunk-claymore", "text_vi": r'Claymore: \"sát thương vật lý 255\".'}],
    })
    assert check_answer(result, evidence()).sources[0]["text_vi"] == 'Claymore: "sát thương vật lý 255".'


def test_unsupported_or_unknown_citations_are_dropped_and_markers_renumbered():
    checked = check_answer(final("A [1]. B [2]. C [3]. D [1, 3].",
                                 ("chunk-claymore", "physical_damage: 999"),
                                 ("chunk-unknown", "anything"),
                                 ("chunk-lks", "physical_damage: 190")), evidence())
    assert checked.dropped == 2
    assert checked.answer == "A. B. C [1]. D [1]."
    assert [item["chunk_id"] for item in checked.sources] == ["chunk-lks"]


def test_repeated_chunk_keeps_one_source_number():
    checked = check_answer(final("X [1]. Y [2].", ("chunk-claymore", "physical_damage: 255"),
                                 ("chunk-claymore", "strength_scaling: A")), evidence())
    assert checked.answer == "X [1]. Y [1]." and len(checked.sources) == 1


def test_only_stat_rows_returned_by_tools_are_shown_and_links_are_removed():
    checked = check_answer(final("See [wiki](https://evil.example) https://x.example [1].",
                                 ("chunk-claymore", "physical_damage: 255"),
                                 stat_ids=["weapons_upgrades:claymore", "weapons_upgrades:made-up"]), evidence())
    assert checked.stats == [STAT]
    assert "http" not in checked.answer and "wiki" in checked.answer


@pytest.mark.parametrize("character", ["a", "1"])
def test_raw_chunk_id_is_replaced_by_a_short_verified_source_number(character):
    chunk_id = character * 64
    item = {**CLAYMORE, "chunk_id": chunk_id}
    checked = check_answer(final(f"Claymore 255 [{chunk_id}].", (chunk_id, "physical_damage: 255")),
                           Evidence(items={chunk_id: item}))
    assert checked.answer == "Claymore 255 [1]."
    assert checked.sources == [item] and checked.dropped == 0


def test_mixed_numeric_and_hash_citations_are_deduplicated_and_unknown_hashes_removed():
    first, second, unknown = "a" * 64, "b" * 64, "c" * 64
    items = {first: {**CLAYMORE, "chunk_id": first}, second: {**LKS, "chunk_id": second}}
    checked = check_answer(final(f"So sánh [{first},\n {second}, {first}, 2, {unknown}].",
                                 (first, "physical_damage: 255"), (second, "physical_damage: 190")),
                           Evidence(items=items))
    assert checked.answer == "So sánh [1][2]."
    assert len(checked.sources) == 2


def test_hash_markers_use_only_sources_whose_quotes_passed_validation():
    first, second, unknown = "a" * 64, "b" * 64, "c" * 64
    items = {first: {**CLAYMORE, "chunk_id": first}, second: {**LKS, "chunk_id": second}}
    checked = check_answer(final(f"A [{first}]. B [{second}]. C [{unknown}]. D [1, {second}, 2].",
                                 (first, "physical_damage: 999"), (second, "physical_damage: 190")),
                           Evidence(items=items))
    assert checked.answer == "A. B [1]. C. D [1]."
    assert checked.sources == [items[second]] and checked.dropped == 1


@pytest.mark.parametrize("uncited", ["b" * 64, "0" * 63 + "1"])
def test_hash_in_evidence_without_a_validated_citation_does_not_create_a_source(uncited):
    first = "a" * 64
    items = {first: {**CLAYMORE, "chunk_id": first}, uncited: {**LKS, "chunk_id": uncited}}
    checked = check_answer(final(f"255 [{first}]. 190 [{uncited}].", (first, "physical_damage: 255")),
                           Evidence(items=items))
    assert checked.answer == "255 [1]. 190."
    assert checked.sources == [items[first]]


def test_normal_bracketed_text_is_preserved():
    chunk_id = "a" * 64
    item = {**CLAYMORE, "chunk_id": chunk_id}
    checked = check_answer(final(f"Tên [Claymore], 255 [{chunk_id}].", (chunk_id, "physical_damage: 255")),
                           Evidence(items={chunk_id: item}))
    assert checked.answer == "Tên [Claymore], 255 [1]."


def test_each_declared_side_needs_its_own_verified_marker():
    answer = final("Claymore 255 [1]. Kiếm còn lại 190 [2].",
                   ("chunk-claymore", "physical_damage: 255"), ("chunk-lks", "physical_damage: 190"))
    answer.comparison_entities = ["Claymore", "Lothric Knight Sword"]
    assert not check_answer(answer, evidence()).missing_reference
    answer.answer = "Claymore 255 [1]. Kiếm còn lại 190 [1]."
    checked = check_answer(answer, evidence())
    assert checked.missing_reference and checked.unmarked == 1 and checked.missing_numbers == {"190"}
    answer.answer = "Claymore 255 [1]. Kiếm còn lại 190 [2]."
    answer.citations[1] = answer.citations[0]
    assert check_answer(answer, evidence()).missing_reference


def test_dropped_named_source_cannot_hide_behind_a_different_marker():
    answer = final("Claymore và Lothric Knight Sword [1].",
                   ("chunk-claymore", "physical_damage: 255"), ("chunk-lks", "physical_damage: 255"))
    assert check_answer(answer, evidence()).missing_reference
    answer.answer = "Claymore [1]."
    assert not check_answer(answer, evidence()).missing_reference


@pytest.mark.parametrize("quote", ["Dark: 27%", "Dark: -27", "bonus 0", "bonus 0.9", "Entity: Claymore"])
def test_header_or_changed_numeric_quote_is_not_evidence(quote):
    item = {**CLAYMORE, "text": "Entity: Claymore | Content: Dark: −27% | bonus 0.95"}
    checked = check_answer(final("Test [1]", ("chunk-claymore", quote)),
                           Evidence(items={"chunk-claymore": item}))
    assert checked.dropped and checked.missing_reference


def test_copied_english_body_with_translated_header_is_not_a_translation():
    answer = final("190 [1].", ("chunk-lks", "physical_damage: 190"))
    answer.citations[0].text_vi = "Nội dung: physical_damage: 190"
    assert "text_vi" not in check_answer(answer, evidence()).sources[0]


def test_empty_source_url_cannot_prove_a_fact():
    data = Evidence(items={"chunk-lks": {**LKS, "source_url": ""}})
    assert check_answer(final("190 [1].", ("chunk-lks", "physical_damage: 190")), data).missing_reference


def test_hidden_facts_do_not_justify_extra_numbers_in_an_effect():
    data = evidence()
    key = "weapons_upgrades:claymore"
    data.stats[key] = {**STAT, "attributes": {"STR": "30"}}
    answer = final("255 sát thương, cần 30 STR [1].", ("chunk-claymore", "physical_damage: 255"))
    assert check_answer(answer, data).missing_numbers == {"30"}
    answer.stat_ids = [key]
    assert not check_answer(answer, data).missing_numbers
