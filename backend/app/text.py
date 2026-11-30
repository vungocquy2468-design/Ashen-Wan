"""Chuẩn hóa chữ dùng chung cho mọi tầng (RAG và storage).

Không import module nào của dự án, nên tầng storage dùng được mà không phụ thuộc ngược lên RAG.
"""
import re
import unicodedata


def normalize(value: str) -> str:
    """Chữ thường, gộp khoảng trắng, đổi dấu nháy cong thành nháy thẳng; giữ dấu tiếng Việt."""
    return " ".join(unicodedata.normalize("NFC", value).replace("’", "'").lower().split())


def intent_text(query: str) -> str:
    """Bỏ dấu tiếng Việt để regex ý định khớp cả câu có dấu lẫn không dấu."""
    return "".join(char for char in unicodedata.normalize("NFD", normalize(query))
                   if unicodedata.category(char) != "Mn").replace("đ", "d")


def term_pattern(term: str) -> str:
    """Regex khớp nguyên cụm theo ranh giới từ."""
    return r"(?<!\w)" + re.escape(term) + r"(?!\w)"


def contains_name(text: str, name: str) -> bool:
    return re.search(term_pattern(name), text) is not None
