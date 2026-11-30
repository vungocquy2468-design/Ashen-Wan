"""Router (Phần B2 trong docs/roadmap.md): câu nào đi pipeline cũ, câu nào cần agent.

Chỉ dùng rule, không gọi LLM hay database, nên câu đơn không tốn thêm request nào.
Bên gọi truyền tên thực thể đã nhận diện (khớp đúng và tên ngắn) để router đếm đối tượng.
"""
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import re
from typing import Any

from app.rag.search_query import MULTIPLE_TARGETS
from app.text import intent_text, normalize


def _vietnamese(*phrases: str) -> re.Pattern[str]:
    # Tiếng Việt khớp trên chữ CÒN dấu: bỏ dấu thì "hơn" trùng "hồn" (linh hồn), "rồi" trùng "rơi" (rơi đồ).
    return re.compile(r"(?<!\w)(?:" + "|".join(phrases) + r")(?!\w)")


def _english(*phrases: str) -> re.Pattern[str]:
    # Tiếng Anh (và cụm Việt không dấu không bị nhập nhằng) khớp trên intent_text().
    return re.compile(r"\b(?:" + "|".join(phrases) + r")\b")


RULES = (
    ("comparison", _vietnamese("so sánh", "khác nhau", "giống nhau", "hơn", "nên chọn", "hay là"),
     _english("so sanh", "khac nhau", "compare\\w*", "versus", "vs", "better", "worse", "stronger", "weaker",
              "difference\\w*")),
    ("multi_step", _vietnamese("rồi", "sau đó", "người đó", "boss đó", "npc đó", "nó ở đâu"),
     _english("sau do", "nguoi do", "and then", "and where", "and who")),
    ("ranking", _vietnamese("mạnh nhất", "cao nhất", "thấp nhất", "tốt nhất", "nặng nhất", "nhẹ nhất", "tất cả",
                            "những vũ khí", "những khiên", "những nhẫn", "những phép"),
     _english("manh nhat", "cao nhat", "tot nhat", "tat ca", "highest", "lowest", "strongest", "best", "top \\d+",
              "all (?:weapons|shields|rings|spells)")),
)


# Hai tên trong câu chưa chắc là hỏi hai đối tượng ("đưa gì cho Andre để tăng Estus Flask?").
# Chỉ tính là nhiều đối tượng khi có từ nối giữa chúng.
CONJUNCTION = _english("va", "and", "or", "hay", "voi", "vs", "versus")


@dataclass(frozen=True, slots=True)
class Route:
    use_agent: bool
    reason: str


def route(query: str, entity_names: Sequence[str]) -> Route:
    """Quyết định trước khi tra cứu. reason dùng cho trace/log (B5)."""
    accented, plain = normalize(query), intent_text(query)
    if len(set(entity_names)) >= 2 and CONJUNCTION.search(plain):
        return Route(True, "multiple_entities")
    for reason, vietnamese, english in RULES:
        if vietnamese.search(accented) or english.search(plain):
            return Route(True, reason)
    return Route(False, "simple")


def escalate(retrieval: Mapping[str, Any]) -> Route:
    """Sau khi pipeline cũ đã tra: thiếu bằng chứng hoặc bị từ chối vì nhiều biến thể -> thử agent một lần.

    Câu biến thể không tồn tại (+99) có cảnh báo riêng và vẫn trả rỗng như cũ, không nâng lên agent.
    """
    if MULTIPLE_TARGETS in retrieval.get("warnings", ()):
        return Route(True, "multiple_targets")
    if not retrieval.get("items") and not retrieval.get("warnings"):
        return Route(True, "no_evidence")
    return Route(False, "pipeline_ok")
