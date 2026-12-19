from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata

from scripts.player_cases import validate


FIXTURES = Path(__file__).parents[1] / "fixtures"


def key(query: str) -> str:
    return re.sub(r"[^\w]", "", unicodedata.normalize("NFC", query.casefold()))


def test_challenge_is_frozen_and_separate_from_earlier_queries():
    data = (FIXTURES / "challenge_cases.json").read_text(encoding="utf-8")
    assert sha256(data.encode()).hexdigest() == "bd2e67caa9ecbcebf81d9160725a3abf39d3ce4ba59845bfb1e7d956bd8490ed"
    cases = json.loads(data)
    validate(cases)
    assert [c["id"] for c in cases] == [f"G{i:03}" for i in range(1, 201)]
    assert Counter(c["group"] for c in cases) == {
        "basic": 20, "description": 25, "slang": 20, "build": 20, "comparison": 20, "boss": 20,
        "quest": 20, "farm": 15, "lore": 15, "follow_up": 15, "boundary": 10,
    }
    assert Counter(c["expect"] for c in cases) == {"answer": 190, "clarify": 5, "insufficient": 5}
    assert all(bool(c.get("history")) == (c["group"] == "follow_up") for c in cases)
    assert all(len(c["source_terms"]) == 2 for c in cases if c["group"] == "comparison")
    old = {key(c["query"]) for path in FIXTURES.glob("*.json")
           if path.stem in {"chat_cases", "player_cases", "pilot_cases", "holdout_cases", "agent_search_queries",
                            "retrieval_queries", "retrieval_queries_extended", "semantic_queries"}
           for c in json.loads(path.read_text(encoding="utf-8"))}
    new = {key(c["query"]) for c in cases}
    assert len(new) == 200 and not new & old
