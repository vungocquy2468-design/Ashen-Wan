"""Match concepts in a passage body, independently of the entity's name."""
from collections import defaultdict
from math import log
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.rag.agent.localized import Document

# The first word in each group is the index term. Keep resources and triggers distinct.
_GROUPS = """
hp health
fp mana
world worlds
restore restores restored restoring restoration recover recovers recovering recovery regain regains heal heals healing regenerate regenerates regeneration regen
critical crit criticals backstab backstabs riposte
kill kills killed killing
hit hits hitting
attack attacks attacking
consecutive successive repeated persists
roll rolls rolling dodge dodging
obscure obscures invisible invisibility
detect detected detection
enemy enemies opponent opponents
attract attracts attracting lure lures
throw throws thrown throwable throwables
increase increases increased boost boosts
reduce reduces reduced
damage dmg
bleed bleeding bloodloss
buildup build
break breaks broken
durability corrodes corrode corrosion
weapon weapons
armor armour
corpse corpses
explode explodes detonate detonates
stagger staggering staggers
cloud clouds mist fog
frost freezing frostbite
ally allies friendly
cast casting caster
unlock unlocks opens open
door doors
thief thieves
block blocking blocks
prince princes
reunion combine combined
rapid firing rapidfire
bolt bolts
pilgrim pilgrims
pillar pillars
pierce pierces piercing
prisoner locked imprisoned
"""
_ROOT = {word: group.split()[0] for group in _GROUPS.strip().splitlines() for word in group.split()}

# Lexical clues only. No entity names, query templates or answers.
CLUES = {
    "đâm lén": "backstab", "đỡ phản": "riposte", "chém trúng": "hit", "hạ địch": "kill enemy",
    "giết": "kill", "hạ gục": "kill", "đánh": "attack", "liên tục": "consecutive",
    "liên tiếp": "consecutive", "đau": "damage ar", "đỡ đòn": "block",
    "lăn": "roll", "né": "dodge", "mờ": "obscure", "giấu": "invisible", "tàng hình": "invisible",
    "phát hiện": "detect", "nhận ra": "detect", "kẻ địch": "enemy", "đối thủ": "opponent",
    "thu hút": "attract", "dụ": "lure", "kéo quái": "attract enemy", "xác sống": "undead enemy",
    "chủ thế giới": "host human world", "trông như": "appearance", "ngoại hình": "appearance", "bóng ma": "phantom",
    "tích tụ": "buildup", "tích": "buildup", "độc nặng": "toxic", "chữa": "cures",
    "đầy": "all", "từ từ": "slowly", "mỗi giây": "second", "tầm": "range",
    "độ bền": "durability", "trang bị": "equipment weapon armor", "sửa": "restore durability",
    "đang mặc": "equipped", "sương": "mist", "axit": "acid", "xác chết": "corpse", "bom": "explode",
    "âm thanh": "sound", "tiếng động": "sound", "ánh sáng": "light", "loạng choạng": "stagger",
    "choáng": "stagger", "sắt": "iron", "thân thể": "flesh", "cơ thể": "body",
    "vòng sáng": "aura", "cứng": "absorption", "bôi": "weapon", "thanh kiếm": "sword weapon",
    "chặt thịt": "butcher", "cây sồi": "oak", "gỗ": "wood", "heo": "pig", "lợn": "pig",
    "ba phát": "three bolts", "bắn liền": "rapid", "ghép": "reunion", "đen": "dark",
    "buồng giam": "cell", "phòng giam": "cell", "trộm": "thief", "mở": "unlock", "cống": "sewer",
    "bức tường cao": "high wall", "khu mộ": "grave", "bị nhốt": "imprisoned",
    "hành hương": "pilgrim", "cây cầu gãy": "broken bridge", "phù thủy": "witch",
    "bán phép": "sorcery trainer", "dạy phép": "sorcery trainer", "cai ngục": "jailer",
    "giai đoạn": "phase", "lao tới": "charge", "tia": "beam", "cột": "pillar", "xuyên": "pierce",
    "đầm lầy": "swamp", "nhà thờ": "cathedral", "nghĩa địa": "cemetery", "độc tố": "poison",
}

_CATEGORIES = {
    "rings": {"ring"}, "shields": {"shield", "greatshield"}, "spells": {"spell", "pyromancy", "miracle"},
    "weapons": {"sword", "greatsword", "crossbow", "axe", "dagger", "bow"},
    "locations": {"location", "area", "map"}, "bosses": {"boss"}, "npcs": {"npc"}, "items": {"key", "item"},
}
_COMMON = set("enemy attack increase reduce damage all weapon armor item spell ring player world skill".split())
_SECTIONS = {"effect", "usage", "general_information", "location", "moveset", "lore", "notes", "description_additional"}


def concepts(tokens: set[str]) -> set[str]:
    return {_ROOT.get(t, t) for t in tokens if len(t) >= 3 or t in {"hp", "fp", "ar"}}


def has_clues(tokens: set[str]) -> bool:
    return len(tokens) >= 2 and bool(tokens.intersection(_ROOT) or any(tokens & c for c in _CATEGORIES.values()))


class DescriptionIndex:
    def __init__(self) -> None:
        self.postings: dict[str, list[int]] = defaultdict(list)
        self.lengths: dict[int, int] = {}

    def add(self, idx: int, section: str, body: set[str]) -> None:
        if section not in _SECTIONS:
            return
        self.lengths[idx] = len(body)
        for term in concepts(body):
            self.postings[term].append(idx)

    def rank(self, clues: set[str], table: str | None, docs: list["Document"]) -> list[int]:
        matched = defaultdict(set)
        weights = {}
        for term in sorted(clues):
            if ids := self.postings.get(term):
                weights[term] = min(6, log(1 + len(self.lengths) / len(ids)))
                for idx in ids:
                    matched[idx].add(term)
        ranked = []
        for idx, terms in matched.items():
            doc = docs[idx]
            if table and table != doc.table:
                continue
            category = clues & _CATEGORIES.get(doc.table, set())
            # A spell or ring may affect a weapon without being one itself.
            if doc.table == "weapons" and clues & {"spell", "ring", "miracle", "pyromancy"}:
                category = set()
            title = clues & doc.title
            if not terms - _COMMON or len(terms | category | title) < 2:
                continue
            # Two clues in a short effect are stronger than incidental mentions in long lore.
            score = sum(weights[t] for t in sorted(terms)) + 2 * len(terms)
            score += 7 * bool(category) + 3 * len(title - terms - category)
            score += 4 * len(terms & {"hp", "fp", "ar", "enemy", "ally", "critical"})
            score += 5 if doc.section in {"effect", "usage"} else 0
            if doc.section == "notes":
                score -= 5
            score -= log(1 + self.lengths[idx] / 12) * 2
            if score >= 13:
                ranked.append((-score, doc.key, idx))
        return [idx for _, _, idx in sorted(ranked)]
