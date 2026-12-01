"""Đối chiếu câu trả lời cuối của agent với bằng chứng công cụ đã trả (không gọi LLM, không tra thêm).

Agent tự chọn nguồn, tự trích đoạn và tự chọn dòng chỉ số. Server chỉ kiểm như kiểm kiểu dữ liệu:
- trích dẫn phải trỏ tới chunk có trong Evidence và đoạn trích phải có nguyên văn trong chunk đó;
  trích dẫn sai bị bỏ cùng ký hiệu [n] của nó, các ký hiệu còn lại được đánh số lại;
- dòng chỉ số chỉ lấy stat_id công cụ đã trả, số đọc từ database;
- URL nguồn lấy từ database, URL trong chữ của model bị xóa.
"""
from dataclasses import dataclass
import logging
import re
from typing import Any

from app.rag.agent.tools import Evidence, FinalAnswer
from app.rag.stats import StatRow
from app.text import normalize

logger = logging.getLogger(__name__)

WORDS = re.compile(r"\w+")
QUOTE_PARTS = re.compile(r"\s*(?:[;|…]|\.\.\.|,\s)\s*")
MARKERS = re.compile(r"\[\s*(\d+(?:\s*,\s*\d+)*)\s*\]")
LINKS = re.compile(r"\[([^\]]*)\]\((?:https?://|www\.)[^)]*\)|https?://\S+|www\.\S+", re.IGNORECASE)


@dataclass
class Checked:
    answer: str
    sources: list[dict[str, Any]]  # Chunk được trích, theo thứ tự [1], [2]…
    stats: list[StatRow]
    dropped: int  # Số trích dẫn bị bỏ vì không khớp bằng chứng.


def _words(text: str) -> str:
    """Chỉ giữ chữ và số theo thứ tự: 'Physical: 255, Magic: 0' và 'physical 255 ; magic 0' như nhau."""
    return " ".join(WORDS.findall(normalize(text)))


def _supports(quote: str, item: dict[str, Any], stats: StatRow | None) -> bool:
    """Mỗi phần của đoạn trích (tách theo ; , | …) phải có nguyên văn trong chunk hoặc dòng chỉ số của nó.

    Bỏ qua dấu câu và hoa thường. Cho phép ghép nhiều chỗ ('physical_damage: 255 ; strength_scaling: A')
    nhưng từng con số, từng cụm vẫn phải có thật.
    """
    attributes = (stats or {}).get("attributes", {})
    haystack = f" {_words(item['text'] + ' | ' + ' | '.join(f'{k} {v}' for k, v in attributes.items()))} "
    parts = [words for part in QUOTE_PARTS.split(quote) if (words := _words(part))]
    return bool(parts) and all(f" {words} " in haystack for words in parts)


def check_answer(final: FinalAnswer, evidence: Evidence) -> Checked:
    renumber: dict[int, int] = {}
    sources: list[dict[str, Any]] = []
    for index, citation in enumerate(final.citations, 1):
        item = evidence.items.get(citation.chunk_id)
        stats = evidence.stats.get(f"{item['table_name']}:{item['entity_id']}") if item else None
        if item is None or not _supports(citation.quote, item, stats):
            logger.warning("Dropped citation %s: %r", citation.chunk_id[:12], citation.quote[:80])
            continue
        if citation.chunk_id not in (source["chunk_id"] for source in sources):
            sources.append(item)
        renumber[index] = next(number for number, source in enumerate(sources, 1)
                               if source["chunk_id"] == citation.chunk_id)

    def remark(match: re.Match[str]) -> str:
        numbers = dict.fromkeys(renumber[int(value)] for value in match[1].split(",") if int(value) in renumber)
        return "".join(f"[{number}]" for number in numbers)

    answer = LINKS.sub(lambda match: match[1] or "", final.answer)
    answer = re.sub(r"[ \t]+([.,;:!?])", r"\1", MARKERS.sub(remark, answer)).strip()
    stats = [evidence.stats[key] for key in dict.fromkeys(final.stat_ids) if key in evidence.stats]
    return Checked(answer, sources, stats, len(final.citations) - len(renumber))
