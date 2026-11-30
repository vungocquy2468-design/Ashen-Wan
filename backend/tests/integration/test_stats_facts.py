import os

import pytest
from sqlalchemy import text

from app.rag.retriever import retrieve
from app.rag.stats import stat_rows
from app.storage.postgres.connection import get_engine
from app.storage.postgres.repositories import get_facts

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


def stats_for(connection, query):
    items = retrieve(connection, None, query)["items"]
    return stat_rows(get_facts(connection, [(item["table_name"], item["entity_id"]) for item in items]))


def test_variant_question_gets_full_stat_row_with_source(connection):
    rows = stats_for(connection, "Claymore Heavy +10 physical damage?")
    assert len(rows) == 1
    row = rows[0]
    assert (row["entity"], row["level"], row["infusion"]) == ("Claymore", "+10", "Heavy")
    assert row["attributes"]["Physical"] == "255"
    assert {"Magic", "Fire", "Lightning", "Dark", "Bleed", "STR scaling", "Souls"} <= set(row["attributes"])
    assert row["source_url"].startswith("https://")


def test_stats_question_without_level_gets_lowest_and_highest_variant(connection):
    rows = stats_for(connection, "Claymore sát thương bao nhiêu?")
    assert [(row["level"], row["infusion"]) for row in rows] == [("+0", "Physical"), ("+10", "Physical")]
    assert rows[0]["attributes"]["STR scaling"] == "D (40.00%)"


def test_get_facts_keeps_order_and_skips_unknown_keys(connection):
    items = retrieve(connection, None, "Claymore sát thương bao nhiêu?")["items"]
    keys = [(item["table_name"], item["entity_id"]) for item in items]
    facts = get_facts(connection, [("weapons", "missing"), *reversed(keys)])
    assert [(fact["table_name"], fact["entity_id"]) for fact in facts] == list(reversed(keys))


@pytest.mark.parametrize("table,name,expected", [
    ("weapons", "Claymore", {"Type": "Greatswords", "STR req": "16", "Weight": "9.0"}),
    ("armor", "Fallen Knight Armor", {"Physical": "12.6", "Poise": "8.7"}),
    ("rings", "Wolf Ring +3", {"Effect": "Increases Poise by 9."}),
    ("spells", "Soul Arrow", {"FP": "7", "INT req": "10"}),
    ("shields_upgrades", "Sunset Shield", {"Stability": "49", "Physical block": "100"}),
])
def test_declared_attributes_match_real_fact_keys(connection, table, name, expected):
    entity_ids = connection.execute(text(
        "SELECT entity_id FROM entities WHERE table_name = :table AND name = :name ORDER BY entity_id"),
        {"table": table, "name": name}).scalars().all()
    rows = stat_rows(get_facts(connection, [(table, entity_id) for entity_id in entity_ids]))
    assert rows and any(expected.items() <= row["attributes"].items() for row in rows)


def test_boss_has_hp_and_absorption(connection):
    entity_ids = connection.execute(text("SELECT entity_id FROM entities WHERE table_name = 'bosses'")).scalars().all()
    rows = stat_rows(get_facts(connection, [("bosses", entity_id) for entity_id in entity_ids]))
    assert any("HP (NG)" in row["attributes"] and "Fire abs" in row["attributes"] for row in rows)
