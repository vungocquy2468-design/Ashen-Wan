from collections.abc import Sequence
import re

from app.api.schemas.source import Source
from app.rag.generator import GeminiError, GeneratedAnswer

CITATIONS = re.compile(r"\[\s*(\d+(?:\s*,\s*\d+)*)\s*\]")
EMBEDDED_LINK = re.compile(r"https?://|www\.|\]\(", re.IGNORECASE)


def _cited_ids(group: str) -> list[int]:
    return [int(value) for value in group.split(",")]


def select_sources(draft: GeneratedAnswer, sources: Sequence[Source]) -> list[Source]:
    cited = set(draft.citations)
    markers = {value for group in CITATIONS.findall(draft.answer) for value in _cited_ids(group)}
    available = {source.id for source in sources}
    # URL và danh tính nguồn luôn lấy từ PostgreSQL, không lấy từ nội dung model sinh.
    if not cited or (markers and cited != markers) or not cited <= available or EMBEDDED_LINK.search(draft.answer):
        raise GeminiError("Gemini returned invalid source references")
    return [source for source in sources if source.id in cited]


def format_answer(draft: GeneratedAnswer) -> str:
    answer = CITATIONS.sub(lambda match: " ".join(f"[{value}]" for value in _cited_ids(match[1])), draft.answer)
    if not CITATIONS.search(answer):
        answer += " " + " ".join(f"[{value}]" for value in sorted(set(draft.citations)))
    return answer
