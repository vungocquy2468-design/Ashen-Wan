"""Bảng chỉ số dựng bằng code từ bảng facts (xem docs/architecture/code-guide.md).

Số liệu không đi qua LLM: code đọc đúng giá trị trong database, đủ thuộc tính theo loại đối tượng,
mỗi dòng kèm nguồn. OpenAI chỉ viết phần giải thích. Module thuần, không gọi database hay model.
"""
from collections.abc import Iterable, Mapping
from typing import Any, TypedDict

type Attributes = tuple[tuple[str, str], ...]  # (khóa trong facts.data, nhãn hiển thị)

DAMAGE: Attributes = (("physical_damage", "Physical"), ("magic_damage", "Magic"), ("fire_damage", "Fire"),
                      ("lightning_damage", "Lightning"), ("dark_damage", "Dark"))
STATUS: Attributes = (("bleed_effect", "Bleed"), ("poison_effect", "Poison"), ("frost_effect", "Frost"))
REQUIREMENTS: Attributes = (("strength_requirement", "STR req"), ("dexterity_requirement", "DEX req"),
                            ("intelligence_requirement", "INT req"), ("faith_requirement", "FAI req"))
SCALING: Attributes = (("strength_scaling", "STR scaling"), ("dexterity_scaling", "DEX scaling"),
                       ("intelligence_scaling", "INT scaling"), ("faith_scaling", "FAI scaling"))
GUARD: Attributes = (("physical_reduction", "Physical block"), ("magic_reduction", "Magic block"),
                     ("fire_reduction", "Fire block"), ("lightning_reduction", "Lightning block"),
                     ("dark_reduction", "Dark block"), ("stability", "Stability"))
HANDLING: Attributes = (("physical_damage_type", "Damage type"), ("critical_damage", "Critical"),
                        ("skill", "Skill"), ("skill_fp_cost", "Skill FP"), ("weight", "Weight"),
                        ("durability", "Durability"))
SPELL: Attributes = (("spell_type", "Type"), ("fp_cost", "FP"), ("attunement_slots", "Slots"),
                     ("intelligence_requirement", "INT req"), ("faith_requirement", "FAI req"), ("effect", "Effect"))

ATTRIBUTES: dict[str, Attributes] = {
    "weapons": (("weapon_type", "Type"),) + DAMAGE + STATUS + REQUIREMENTS + SCALING + HANDLING + GUARD,
    "shields": (("shield_type", "Type"),) + GUARD + DAMAGE + REQUIREMENTS + SCALING + HANDLING,
    "weapons_upgrades": DAMAGE + STATUS + SCALING + (("souls", "Souls"),),
    "shields_upgrades": GUARD + DAMAGE + STATUS + SCALING + (("souls", "Souls"),),
    "armor": (("physical_defence", "Physical"), ("strike_defence", "Strike"), ("slash_defence", "Slash"),
              ("thrust_defence", "Thrust"), ("magic_defence", "Magic"), ("fire_defence", "Fire"),
              ("lightning_defence", "Lightning"), ("dark_defence", "Dark"), ("poise", "Poise"),
              ("bleed_resistance", "Bleed res"), ("poison_resistance", "Poison res"),
              ("frost_resistance", "Frost res"), ("curse_resistance", "Curse res"), ("weight", "Weight"),
              ("durability", "Durability"), ("armor_set", "Set")),
    "rings": (("effect", "Effect"), ("weight", "Weight")),
    "spells": SPELL, "sorceries": SPELL, "pyromancies": SPELL, "miracles": SPELL,
    "bosses": (("hp_ng0", "HP (NG)"), ("souls_ng0", "Souls (NG)"), ("poise_ng0", "Poise"),
               ("standard_absorption", "Standard abs"), ("strike_absorption", "Strike abs"),
               ("slash_absorption", "Slash abs"), ("thrust_absorption", "Thrust abs"),
               ("magic_absorption", "Magic abs"), ("fire_absorption", "Fire abs"),
               ("lightning_absorption", "Lightning abs"), ("dark_absorption", "Dark abs"),
               ("bleed_susceptibility", "Bleed"), ("poison_susceptibility", "Poison"),
               ("frost_susceptibility", "Frost"), ("location", "Location")),
}
EMPTY = ("", None)


class StatRow(TypedDict):
    entity: str
    table: str
    level: str
    infusion: str
    attributes: dict[str, str]  # nhãn -> giá trị, giữ thứ tự khai báo
    source_url: str


def _value(data: Mapping[str, Any], key: str) -> str | None:
    value = data.get(key)
    if value in EMPTY:
        return None
    percent = data.get(f"{key}_percent")
    # Scaling kèm phần trăm nếu có: "D (40.00%)".
    return f"{value} ({percent})" if percent not in (*EMPTY, "-") else str(value)


def stat_row(table_name: str, data: Mapping[str, Any]) -> StatRow | None:
    """Một dòng bảng chỉ số từ facts.data; None nếu loại này không có thuộc tính khai báo."""
    attributes = {label: value for key, label in ATTRIBUTES.get(table_name, ())
                  if (value := _value(data, key)) is not None}
    if not attributes:
        return None
    return {"entity": str(data.get("name", "")), "table": table_name, "level": str(data.get("level") or ""),
            "infusion": str(data.get("infusion") or ""), "attributes": attributes,
            "source_url": str(data.get("source_url", ""))}


def stat_rows(facts: Iterable[Mapping[str, Any]]) -> list[StatRow]:
    """Dòng bảng chỉ số cho các dòng facts {table_name, entity_id, data}; mỗi bản ghi một lần, giữ thứ tự."""
    seen: set[tuple[str, str]] = set()
    rows = []
    for fact in facts:
        key = (fact["table_name"], fact["entity_id"])
        if key in seen:
            continue
        seen.add(key)
        if row := stat_row(fact["table_name"], fact["data"]):
            rows.append(row)
    return rows
