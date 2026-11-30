"""Validator (Phần B4 trong docs/roadmap.md): kiểm tra câu trả lời của agent bằng code, không gọi LLM.

Ba quy tắc:
1. Phải trích dẫn ít nhất một chunk, và mọi chunk_id trích dẫn phải có trong EvidenceStore.
2. Mọi con số trong câu trả lời phải có trong bằng chứng đã trích dẫn (hoặc trong câu hỏi).
3. Tên thực thể nhắc trong câu trả lời phải xuất hiện trong bằng chứng đã trích dẫn.
Mỗi câu chỉ được 1 request Gemini nên không cho viết lại: drop_unsupported (B4b) bỏ những câu có số
hoặc tên không có nguồn, giữ phần còn lại.
"""
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
import re
from typing import Any

from app.text import contains_name, normalize

NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
CITATION_MARK = re.compile(r"\[\d+\]")  # Ký hiệu nguồn kiểu [1] không phải số liệu.
MIN_NAME_LENGTH = 4  # Bỏ tên quá ngắn dễ trùng chữ thường.
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")  # "9.0" không tách vì sau dấu chấm không có khoảng trắng.
SOURCE_PROBLEMS = ("number_not_in_evidence", "name_not_in_evidence")


@dataclass(frozen=True, slots=True)
class Validation:
    ok: bool
    problems: tuple[str, ...]


def number_values(token: str) -> set[float]:
    """Các cách đọc một số: '9,5' là 9.5; '10.000' có thể là 10000 (cách viết Việt) hoặc 10.0."""
    values = {float(token.replace(",", "."))} if token.count(",") + token.count(".") <= 1 else set()
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", token):
        values.add(float(re.sub(r"[.,]", "", token)))
    return values


def numbers_in(text: str) -> set[float]:
    return {value for token in NUMBER.findall(CITATION_MARK.sub(" ", text)) for value in number_values(token)}


def _evidence_text(item: Mapping[str, Any]) -> str:
    return " ".join(str(item.get(key) or "") for key in ("text", "entity_name", "level", "infusion"))


def validate_answer(answer: str, cited_ids: Sequence[str], evidence: Mapping[str, Mapping[str, Any]],
                    question: str = "", known_names: Iterable[str] = ()) -> Validation:
    """evidence: EvidenceStore.items (chunk_id -> item). known_names: tên thực thể trong database."""
    problems = []
    if not cited_ids:
        problems.append("no_citation: cite at least one chunk_id")
    unknown = [chunk_id for chunk_id in cited_ids if chunk_id not in evidence]
    problems += [f"unknown_citation: {chunk_id}" for chunk_id in unknown]

    cited = " ".join(_evidence_text(evidence[chunk_id]) for chunk_id in cited_ids if chunk_id in evidence)
    allowed = numbers_in(cited) | numbers_in(question)
    for token in dict.fromkeys(NUMBER.findall(CITATION_MARK.sub(" ", answer))):
        if not number_values(token) & allowed:
            problems.append(f"number_not_in_evidence: {token}")

    answer_text, cited_text = normalize(answer), normalize(cited)
    for name in sorted(set(known_names)):
        normalized = normalize(name)
        if (len(normalized) >= MIN_NAME_LENGTH and contains_name(answer_text, normalized)
                and not contains_name(cited_text, normalized)):
            problems.append(f"name_not_in_evidence: {name}")
    return Validation(not problems, tuple(problems))


def drop_unsupported(answer: str, cited_ids: Sequence[str], evidence: Mapping[str, Mapping[str, Any]],
                     question: str = "", known_names: Iterable[str] = ()) -> tuple[str, int]:
    """B4b: bỏ từng câu có số hoặc tên không nằm trong bằng chứng đã trích.

    Trả (câu trả lời còn lại, số câu đã bỏ). Giữ xuống dòng để danh sách Markdown không bị dính.
    """
    known_names = tuple(known_names)
    kept_lines, dropped = [], 0
    for line in answer.split("\n"):
        kept = []
        for sentence in SENTENCE_END.split(line):
            problems = validate_answer(sentence, cited_ids, evidence, question, known_names).problems
            if any(problem.startswith(SOURCE_PROBLEMS) for problem in problems):
                dropped += 1
            else:
                kept.append(sentence)
        if kept or not line.strip():
            kept_lines.append(" ".join(kept))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(kept_lines)).strip(), dropped
