"""Đối chiếu câu trả lời cuối của agent với bằng chứng công cụ đã trả (không gọi LLM, không tra thêm).

Agent tự chọn nguồn, tự trích đoạn và tự chọn dòng chỉ số. Server chỉ kiểm như kiểm kiểu dữ liệu:
- trích dẫn phải trỏ tới chunk có trong Evidence và đoạn trích phải có nguyên văn trong chunk đó;
  trích dẫn sai bị bỏ cùng ký hiệu [n] của nó, các ký hiệu còn lại được đánh số lại;
- thiếu nguồn được đánh dấu hoặc thiếu một bên so sánh thì service không công bố câu trả lời;
- dòng chỉ số chỉ lấy stat_id công cụ đã trả, số đọc từ database;
- URL nguồn lấy từ database, URL trong chữ của model bị xóa.
"""
from dataclasses import dataclass
import logging
import re
from typing import Any

from app.rag.agent.numbers import unmatched_numbers
from app.rag.agent.tools import SOURCE_TEXT_CHARS, Evidence, FinalAnswer
from app.rag.stats import StatRow
from app.text import contains_name, normalize

logger = logging.getLogger(__name__)

WORDS = re.compile(r"(?<!\w)[+−-]?\d+(?:[.,]\d+)*%?|\w+")
QUOTE_PARTS = re.compile(r"\s*(?:[;|…]|\.\.\.|,\s)\s*")
REFERENCE = r"(?:[0-9a-fA-F]{64}|source-\d+|\d+)"
MARKERS = re.compile(rf"\[\s*({REFERENCE}(?:\s*,\s*{REFERENCE})*)\s*\]")
LINKS = re.compile(r"\[([^\]]*)\]\((?:https?://|www\.)[^)]*\)|https?://\S+|www\.\S+", re.IGNORECASE)


@dataclass
class Checked:
    answer: str
    sources: list[dict[str, Any]]  # Chunk được trích, theo thứ tự [1], [2]…
    stats: list[StatRow]
    dropped: int  # Số trích dẫn bị bỏ vì không khớp bằng chứng.
    missing_reference: bool
    missing_numbers: set[str]
    unmarked: int


def _words(text: str) -> str:
    """Chỉ giữ chữ và số theo thứ tự: 'Physical: 255, Magic: 0' và 'physical 255 ; magic 0' như nhau."""
    return " ".join(WORDS.findall(normalize(text).replace("−", "-")))


def _supports(quote: str, item: dict[str, Any], stats: StatRow | None) -> bool:
    """Mỗi phần của đoạn trích (tách theo ; , | …) phải có nguyên văn trong chunk hoặc dòng chỉ số của nó.

    Bỏ qua dấu câu và hoa thường. Cho phép ghép nhiều chỗ ('physical_damage: 255 ; strength_scaling: A')
    nhưng từng con số, từng cụm vẫn phải có thật.
    """
    attributes = (stats or {}).get("attributes", {})
    text = item["text"][:SOURCE_TEXT_CHARS]
    fields = [text.split("Content: ", 1)[-1], *(f"{k} {v}" for k, v in attributes.items())]
    haystacks = [f" {_words(value)} " for value in fields]
    parts = [words for part in QUOTE_PARTS.split(quote) if (words := _words(part))]
    return bool(parts) and all(any(f" {words} " in text for text in haystacks) for words in parts)


def _translation(text: str, original: str) -> str:
    # Một số phản hồi chỉ dịch tiêu đề hoặc escape dấu nháy hai lần.
    text = re.sub(r'\\+"', '"', text).strip()
    body = _words(original.partition("Content: ")[2])
    translated = _words(text)
    if not translated or translated == _words(original) or (body and translated.endswith(body)):
        return ""
    return text


def check_answer(final: FinalAnswer, evidence: Evidence) -> Checked:
    renumber: dict[str, int] = {}
    sources: list[dict[str, Any]] = []
    evidence_text: list[str] = []
    source_numbers: dict[str, int] = {}
    dropped_entities: set[str] = set()
    translations = {translation.chunk_id: translation.text_vi for translation in final.source_translations}
    for index, citation in enumerate(final.citations, 1):
        key = evidence.aliases.get(citation.chunk_id, citation.chunk_id)
        item = evidence.items.get(key)
        stat_key = f"{item['table_name']}:{item['entity_id']}" if item else ""
        row = evidence.stats.get(stat_key)
        if item is None or not (item.get("source_url") or "").strip() or not _supports(citation.quote, item, row):
            if item and item.get("entity_name"):
                dropped_entities.add(normalize(item["entity_name"]))
            logger.warning("Dropped citation %s: %r", citation.chunk_id[:12], citation.quote[:80])
            continue
        if key not in source_numbers:
            sources.append(dict(item))
            source_numbers[key] = len(sources)
            # Không dùng facts ẩn của một mục khác để hợp thức hóa con số ngoài đoạn trích.
            values = row["attributes"].values() if row and stat_key in final.stat_ids else ()
            evidence_text.append(" ".join([item["text"][:SOURCE_TEXT_CHARS], *map(str, values)]))
        number = renumber[str(index)] = source_numbers[key]
        source = sources[number - 1]
        translation = citation.text_vi or translations.get(citation.chunk_id, "")
        if translated := _translation(translation, item["text"][:SOURCE_TEXT_CHARS]):
            source.setdefault("text_vi", translated)

    marked: set[int] = set()
    missing_reference = False

    def remark(match: re.Match[str]) -> str:
        nonlocal missing_reference
        numbers = []
        for value in match[1].split(","):
            value = value.strip()
            if len(value) == 64 or value.startswith("source-"):
                number = source_numbers.get(evidence.aliases.get(value, value.lower()))
            else:
                number = renumber.get(value.lstrip("0") or "0")
            if number is not None:
                numbers.append(number)
                marked.add(number)
            else:
                missing_reference = True
        return "".join(f"[{number}]" for number in dict.fromkeys(numbers))

    answer = LINKS.sub(lambda match: match[1] or "", final.answer)
    answer = re.sub(r"[ \t]+([.,;:!?])", r"\1", MARKERS.sub(remark, answer)).strip()
    stats = [evidence.stats[key] for key in dict.fromkeys(final.stat_ids) if key in evidence.stats]
    compared = {normalize(name) for name in final.comparison_entities}
    supported = {normalize(sources[i - 1].get("entity_name", "")) for i in marked}
    if compared and (len(compared) < 2 or not compared <= supported):
        missing_reference = True
    if any(contains_name(normalize(answer), name) for name in dropped_entities - supported):
        missing_reference = True
    return Checked(answer, sources, stats, len(final.citations) - len(renumber), missing_reference,
                   unmatched_numbers(answer, evidence_text), len(sources) - len(marked))
