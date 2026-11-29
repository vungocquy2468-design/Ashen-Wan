from dataclasses import dataclass
import re

from app.rag.search_query import intent_text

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


def learning_topic(query: str) -> LearningTopic | None:
    text = intent_text(query)
    if not LEARNING_QUESTION.search(text):
        return None
    matches = [topic for topic in LEARNING_TOPICS if topic.pattern.search(text)]
    return matches[0] if len(matches) == 1 else None
