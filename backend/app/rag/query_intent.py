from dataclasses import dataclass
import re

from app.rag.entity_resolution import is_service_query
from app.text import intent_text, normalize

# Thứ tự section ưu tiên khi lấy chunk theo tên (repositories.find_named_chunks).
SERVICE_SECTIONS = ("general_information", "facts", "description", "dialogue", "lore", "notes", "stats")
LORE_SECTIONS = ("lore", "description", "stats")
STATS_SECTIONS = ("stats", "upgrade", "description", "lore")
GENERAL_SECTIONS = ("general_information", "description", "facts", "lore", "dialogue", "notes", "location", "stats")
LOCATION_SECTIONS = ("location", "item_drops", "general_information", "availability", "description")
LORE_WORDS = ("lore", "cốt truyện", "description", "mô tả")
STATS_WORDS = re.compile(
    r"\b(?:stats?|hp|poise|damage|scaling|absorption|resistance|defen[cs]e|sát thương|máu|kháng|thông số)\b")

LEARNING_QUESTION = re.compile(r"\b(?:hoc|day|learn\w*|teach\w*|trainers?|teachers?)\b")


@dataclass(frozen=True, slots=True)
class LearningTopic:
    name: str
    stem: str
    pattern: re.Pattern[str]


LEARNING_TOPICS = (
    LearningTopic("pyromancy", "pyroman", re.compile(
        r"\b(?:pyroman\w*|hoa (?:thuat|phap)|(?:phep|phap)(?: thuat)?(?: he)? (?:hoa|lua))\b")),
    LearningTopic("sorcery", "sorcer", re.compile(r"\b(?:sorcer\w*|(?:phep|phap)(?: thuat)? linh hon)\b")),
    LearningTopic("miracles", "miracle", re.compile(r"\b(?:miracles?|phep mau|than thuat)\b")),
)


def section_priority(query: str, level: str | None = None, infusion: str | None = None) -> tuple[str, ...]:
    """Section nào nên đọc trước, theo ý định câu hỏi.

    Câu hỏi dịch vụ cần vai trò NPC trước các hàng chỉ số lặp lại; hỏi lore cần mô tả;
    hỏi chỉ số hoặc có cấp/infusion cần bảng chỉ số.
    """
    text = normalize(query)
    variant = level is not None or infusion is not None
    if is_service_query(query) and not variant:
        return SERVICE_SECTIONS
    if any(word in text for word in LORE_WORDS):
        return LORE_SECTIONS
    if variant or STATS_WORDS.search(text):
        return STATS_SECTIONS
    return GENERAL_SECTIONS


def learning_topic(query: str) -> LearningTopic | None:
    text = intent_text(query)
    if not LEARNING_QUESTION.search(text):
        return None
    matches = [topic for topic in LEARNING_TOPICS if topic.pattern.search(text)]
    return matches[0] if len(matches) == 1 else None
