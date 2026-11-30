from app.rag.stats import ATTRIBUTES, stat_row, stat_rows

# Giá trị lấy từ facts thật của database (rút gọn).
CLAYMORE_HEAVY_10 = {"name": "Claymore", "level": "+10", "infusion": "Heavy", "physical_damage": "255",
                     "magic_damage": "0", "fire_damage": "0", "lightning_damage": "0", "dark_damage": "0",
                     "bleed_effect": "0", "poison_effect": "0", "frost_effect": "0", "strength_scaling": "A",
                     "strength_scaling_percent": "", "dexterity_scaling": "-", "dexterity_scaling_percent": "",
                     "intelligence_scaling": "-", "faith_scaling": "-", "souls": "2120",
                     "source_url": "https://darksouls3.wikidot.com/equipmentgroup:claymore"}
CLAYMORE_PHYSICAL_0 = {"name": "Claymore", "level": "+0", "infusion": "Physical", "physical_damage": "138",
                       "strength_scaling": "D", "strength_scaling_percent": "40.00%", "dexterity_scaling": "D",
                       "dexterity_scaling_percent": "35.00%", "souls": "-"}
FALLEN_KNIGHT_ARMOR = {"name": "Fallen Knight Armor", "slot": "", "poise": "8.7", "weight": "9.2",
                       "physical_defence": "12.6", "armor_set": "Fallen Knight Set",
                       "source_url": "https://darksouls3.wikidot.com/armor:fallen-knight-armor"}


def test_upgrade_row_has_every_damage_type_scaling_and_source():
    row = stat_row("weapons_upgrades", CLAYMORE_HEAVY_10)
    assert (row["entity"], row["level"], row["infusion"]) == ("Claymore", "+10", "Heavy")
    assert row["attributes"]["Physical"] == "255"
    assert row["attributes"]["STR scaling"] == "A"  # Bản Heavy +10 không có phần trăm trong dữ liệu.
    assert row["attributes"]["DEX scaling"] == "-"  # "-" là dữ liệu (không scale), vẫn hiện.
    assert row["attributes"]["Souls"] == "2120"
    assert list(row["attributes"])[:5] == ["Physical", "Magic", "Fire", "Lightning", "Dark"]
    assert row["source_url"].endswith("equipmentgroup:claymore")


def test_scaling_shows_percent_when_the_data_has_it():
    row = stat_row("weapons_upgrades", CLAYMORE_PHYSICAL_0)
    assert row["attributes"]["STR scaling"] == "D (40.00%)"
    assert row["attributes"]["DEX scaling"] == "D (35.00%)"


def test_empty_values_are_left_out():
    row = stat_row("armor", FALLEN_KNIGHT_ARMOR)
    assert "Slot" not in row["attributes"]
    assert row["attributes"] == {"Physical": "12.6", "Poise": "8.7", "Weight": "9.2", "Set": "Fallen Knight Set"}


def test_types_without_numeric_attributes_produce_no_row():
    assert stat_row("npcs", {"name": "Karla", "location": "Irithyll Dungeon"}) is None
    assert stat_row("weapons", {"name": "Claymore", "lore": "A large sword"}) is None


def test_rows_are_unique_per_record_and_keep_order():
    facts = [{"table_name": "armor", "entity_id": "fk", "data": FALLEN_KNIGHT_ARMOR},
             {"table_name": "weapons_upgrades", "entity_id": "c10", "data": CLAYMORE_HEAVY_10},
             {"table_name": "armor", "entity_id": "fk", "data": FALLEN_KNIGHT_ARMOR},
             {"table_name": "npcs", "entity_id": "karla", "data": {"name": "Karla"}}]
    assert [row["entity"] for row in stat_rows(facts)] == ["Fallen Knight Armor", "Claymore"]


def test_every_table_declares_unique_labels():
    for table, attributes in ATTRIBUTES.items():
        labels = [label for _, label in attributes]
        assert len(labels) == len(set(labels)), table
