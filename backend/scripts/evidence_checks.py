"""Shared evidence checks for local CSV, retrieval and chat evaluation."""
import json
from pathlib import Path
import re


def contains(text: str, term: str) -> bool:
    # Avoid matching 19 in 190 or "level: +1" in "level: +10".
    suffix = r"(?!\d)" if term[-1].isdigit() else ""
    prefix = r"(?<!\d)" if term[0].isdigit() else ""
    return re.search(prefix + re.escape(term) + suffix, text, re.IGNORECASE) is not None


def supports(source: dict, name: str, terms: list[str]) -> bool:
    return (source.get("entity_name") == name and bool((source.get("source_url") or "").strip())
            and all(contains(source.get("text") or "", term) for term in terms))


def load_alternatives(path: Path, cases: list[dict]) -> dict:
    """Nguồn đã duyệt cho từng mục tiêu. Không sửa bộ hồi quy để chấm lại."""
    rules = path.with_suffix(".alternatives.json")
    if not rules.is_file():
        return {}
    alternatives = json.loads(rules.read_text(encoding="utf-8"))
    targets = {c["id"]: c.get("source_terms", {}) for c in cases if c["expect"] == "answer"}
    for key, names in alternatives.items():
        owners = {name: name for name in targets.get(key, {})}
        for name, options in names.items():
            if name not in targets.get(key, {}) or not options:
                raise ValueError(f"{key}: invalid alternative target {name}")
            for option in options:
                if owners.setdefault(option["entity"], name) != name:
                    raise ValueError(f"{key}: one entity cannot prove two comparison targets")
                if (not all(option[k].strip() for k in ("entity", "table", "url"))
                        or not all(isinstance(option[k], list) and option[k] and all(t.strip() for t in option[k])
                                   for k in ("terms", "answer_terms"))):
                    raise ValueError(f"{key}: incomplete alternative for {name}")
    return alternatives


def supports_alternative(source: dict, rule: dict) -> bool:
    return (source.get("table_name") == rule["table"] and source.get("source_url") == rule["url"]
            and supports(source, rule["entity"], rule["terms"]))


def equivalent_targets(response: dict, answer: str, rules: dict) -> set[str]:
    """Chỉ chấp nhận một đoạn đã dẫn đủ điều kiện. Không ghép các đoạn rời."""
    matched = set()
    for name, options in rules.items():
        for rule in options:
            if not all(contains(answer, term) for term in rule["answer_terms"]):
                continue
            if any(s.get("id") and f"[{s['id']}]" in response["answer"] and supports_alternative(s, rule)
                   for s in response["sources"]):
                matched.add(name)
                break
    return matched
