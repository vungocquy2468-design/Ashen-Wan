"""Shared evidence checks for local CSV, retrieval and chat evaluation."""
import re


def contains(text: str, term: str) -> bool:
    # Avoid matching 19 in 190 or "level: +1" in "level: +10".
    suffix = r"(?!\d)" if term[-1].isdigit() else ""
    prefix = r"(?<!\d)" if term[0].isdigit() else ""
    return re.search(prefix + re.escape(term) + suffix, text, re.IGNORECASE) is not None


def supports(source: dict, name: str, terms: list[str]) -> bool:
    return (source.get("entity_name") == name and bool((source.get("source_url") or "").strip())
            and all(contains(source.get("text") or "", term) for term in terms))
