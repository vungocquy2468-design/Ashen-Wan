import pytest
from pydantic import ValidationError

from app.config import Settings


@pytest.mark.parametrize("rounds", [0, 4, 6])
def test_environment_cannot_raise_the_three_round_ceiling(monkeypatch, rounds):
    monkeypatch.setenv("AGENT_MAX_ROUNDS", str(rounds))
    with pytest.raises(ValidationError):
        Settings()


@pytest.mark.parametrize("rounds", [1, 2, 3])
def test_smaller_round_budgets_remain_supported(monkeypatch, rounds):
    monkeypatch.setenv("AGENT_MAX_ROUNDS", str(rounds))
    assert Settings().agent_max_rounds == rounds
