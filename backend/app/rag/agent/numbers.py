"""Đối chiếu số viết bằng chữ số trong câu trả lời với các nguồn đã kiểm."""
from collections.abc import Sequence
import re


NUMBER = re.compile(r"(?<!\w)[+−-]?\d+(?:[.,]\d+)*(?:\s*%)?")
GROUP = re.compile(r"\[\d+\](?:\s*\[\d+\])*")
CARDINALS = {word: str(i) for i, word in enumerate("zero one two three four five six seven eight nine ten".split())}


def numbers(text: str) -> set[str]:
    # Dấu gạch giữa hai số là khoảng, khác với mức hấp thụ âm.
    text = re.sub(r"(?<=\d)[-–](?=\d)", " ", text)
    values = set()
    for match in NUMBER.finditer(text):
        value = match[0].replace("−", "-").lstrip("+").replace(" ", "")
        if re.fullmatch(r"-?[1-9]\d{0,2}(?:[.,]\d{3})+", value):
            value = re.sub(r"[.,]", "", value)
        values.add(value.replace(",", "."))
    return values


def unmatched_numbers(answer: str, evidence: Sequence[str]) -> set[str]:
    """Mỗi nhóm [n] kiểm phần ngay trước nó. Đoạn cuối kiểm với toàn bộ nguồn.

    Đây là cảnh báo vì phép tính, số thứ tự và cách trình bày đơn vị có thể khác bản gốc.
    """
    answer = re.sub(r"(?m)^[ \t]*\d+[.)]\s+", "", answer)
    available = [numbers(text) | {CARDINALS[w] for w in re.findall(r"\b[a-z]+\b", text.lower()) if w in CARDINALS}
                 for text in evidence]
    missing: set[str] = set()
    start = 0
    for group in GROUP.finditer(answer):
        ids = [int(value) for value in re.findall(r"\d+", group[0])]
        supported = set().union(*(available[i - 1] for i in ids if 1 <= i <= len(available)))
        missing.update(numbers(answer[start:group.start()]) - supported)
        start = group.end()
    missing.update(numbers(answer[start:]) - set().union(*available))
    return missing
