from decimal import Decimal

import pytest

from engine.cards import Card
from training.ai_strategy import choose_ai_action


HERO = (Card(14, "s"), Card(14, "h"))


def _decision(**overrides):
    args = dict(
        hole_cards=HERO,
        board=(),
        pot=10,
        call_amount=2,
        stack=100,
        street_committed=0,
        current_bet=2,
        min_raise=2,
        can_raise=True,
        opponent_count=1,
        difficulty="advanced",
        profile="balanced",
        tournament_format="sng",
        tournament_stage="middle",
        seed=7,
    )
    args.update(overrides)
    return choose_ai_action(**args)


def test_advanced_decision_is_seeded_and_uses_monte_carlo():
    first = _decision()
    second = _decision()
    assert first == second
    assert first.iterations == 360
    assert 0 <= first.equity <= 1
    assert first.action in {"fold", "call", "raise", "all_in"}


def test_preflop_premium_hand_does_not_fold_to_small_price():
    result = _decision(call_amount=1, current_bet=1, pot=10)
    assert result.action in {"call", "raise", "all_in"}


def test_bubble_adjustment_is_more_conservative_than_middle_stage():
    middle = _decision(
        hole_cards=(Card(8, "s"), Card(7, "h")),
        board=(Card(2, "c"), Card(5, "d"), Card(9, "h")),
        pot=10, call_amount=4, current_bet=4,
        tournament_stage="middle",
    )
    bubble = _decision(
        hole_cards=(Card(8, "s"), Card(7, "h")),
        board=(Card(2, "c"), Card(5, "d"), Card(9, "h")),
        pot=10, call_amount=4, current_bet=4,
        tournament_stage="bubble",
    )
    assert bubble.required_equity > middle.required_equity
    assert bubble.action in {"fold", "call", "raise", "all_in"}


def test_sng_and_mtt_context_are_preserved():
    sng = _decision(tournament_format="sng")
    mtt = _decision(tournament_format="mtt")
    assert sng.tournament_format == "sng"
    assert mtt.tournament_format == "mtt"
    assert mtt.required_equity >= sng.required_equity


def test_no_bet_when_raise_is_not_available():
    result = _decision(call_amount=0, current_bet=0, pot=8, can_raise=False)
    assert result.action == "check"
    assert result.raise_to is None


@pytest.mark.parametrize("difficulty,iterations", [
    ("beginner", 80), ("intermediate", 180), ("advanced", 360),
])
def test_difficulty_controls_computation(difficulty, iterations):
    result = _decision(difficulty=difficulty)
    assert result.iterations == iterations
    assert result.difficulty == difficulty


def test_invalid_tournament_and_card_inputs_are_rejected():
    with pytest.raises(ValueError, match="unsupported tournament_format"):
        _decision(tournament_format="turbo")
    with pytest.raises(ValueError, match="duplicate cards"):
        _decision(board=(Card(14, "s"), Card(2, "c"), Card(3, "d")))
    with pytest.raises(ValueError, match="opponent_count"):
        _decision(opponent_count=0)
