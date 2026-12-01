from app.rag.agent.answer import check_answer
from app.rag.agent.tools import Evidence, FinalAnswer

CLAYMORE = {"chunk_id": "chunk-claymore", "table_name": "weapons_upgrades", "entity_id": "claymore",
            "text": "Entity: Claymore | level: +10 | Content: physical_damage: 255 ; strength_scaling: A"}
LKS = {"chunk_id": "chunk-lks", "table_name": "weapons_upgrades", "entity_id": "lks",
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
