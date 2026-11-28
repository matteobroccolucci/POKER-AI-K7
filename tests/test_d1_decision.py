import pytest

from engine.cards import Card
from engine.decision import DecisionResult, analyze_decision
from engine.ranges import HandRange, parse_range


def cards(*labels):
    return tuple(Card.from_string(label) for label in labels)


def fixed_range(*labels):
    result = HandRange()
    result.add_combo(cards(*labels))
    return result


def test_decision_engine_recommends_call_when_call_ev_is_positive():
    result = analyze_decision(
        fixed_range("As", "Ad"),
        fixed_range("Kh", "Kc"),
        cards("2s", "7d", "9c", "Jh", "Qs"),
        pot=100,
        call_amount=25,
        iterations=100,
        seed=1,
    )
    assert isinstance(result, DecisionResult)
    assert result.equity.equity == 1.0
    assert result.call.ev == pytest.approx(100.0)
    assert result.recommendation == "call"
    assert result.raise_action is None


def test_decision_engine_recommends_fold_when_call_ev_is_negative():
    result = analyze_decision(
        fixed_range("As", "Ad"),
        fixed_range("Kh", "Kc"),
        cards("2s", "7d", "9c", "Jh", "Ks"),
        pot=100,
        call_amount=50,
        iterations=100,
        seed=2,
    )
    assert result.call.ev < 0
    assert result.recommendation == "fold"


def test_decision_engine_can_recommend_raise_with_fold_equity():
    result = analyze_decision(
        fixed_range("As", "Ad"),
        fixed_range("Kh", "Kc"),
        cards("2s", "7d", "9c", "Jh", "Qs"),
        pot=100,
        call_amount=25,
        raise_amount=50,
        opponent_fold_probability=1.0,
        iterations=100,
        seed=3,
    )
    assert result.raise_action is not None
    assert result.recommendation == "raise"


def test_decision_engine_reports_pot_odds_and_required_equity():
    result = analyze_decision(
        fixed_range("As", "Ad"),
        fixed_range("Kh", "Kc"),
        cards("2s", "7d", "9c", "Jh", "Qs"),
        pot=100,
        call_amount=50,
        iterations=100,
        seed=4,
    )
    assert result.pot_odds == pytest.approx(1 / 3)
    assert result.required_equity == pytest.approx(1 / 3)


def test_decision_engine_respects_seeded_range_equity():
    hero = parse_range("AA, KK@0.5")
    villain = parse_range("QQ, JJ@0.25")
    board = cards("2s", "7d", "9c")
    first = analyze_decision(hero, villain, board, 100, 25, iterations=250, seed=5)
    second = analyze_decision(hero, villain, board, 100, 25, iterations=250, seed=5)
    assert first == second


def test_equal_ev_prefers_fold_to_avoid_extra_variance():
    result = analyze_decision(
        fixed_range("As", "Ad"),
        fixed_range("Kh", "Kc"),
        cards("2s", "7d", "9c", "Jh", "Ks"),
        pot=100,
        call_amount=100,
        iterations=100,
        seed=6,
    )
    assert result.call.ev == pytest.approx(0.0)
    assert result.recommendation == "fold"


def test_invalid_ranges_are_rejected():
    with pytest.raises(TypeError, match="hero_range"):
        analyze_decision(
            "AA", parse_range("KK"), cards("2s", "7d", "9c", "Jh", "Qs"),
            100, 20, iterations=10,
        )


def test_invalid_raise_fold_probability_is_rejected():
    with pytest.raises(ValueError, match="equity"):
        analyze_decision(
            fixed_range("As", "Ad"), fixed_range("Kh", "Kc"),
            cards("2s", "7d", "9c", "Jh", "Qs"),
            100, 20, raise_amount=40, opponent_fold_probability=1.2,
            iterations=10,
        )


def test_call_amount_validation_is_delegated_to_ev_engine():
    with pytest.raises(ValueError, match="call_amount"):
        analyze_decision(
            fixed_range("As", "Ad"), fixed_range("Kh", "Kc"),
            cards("2s", "7d", "9c", "Jh", "Qs"),
            100, 0, iterations=10,
        )


def test_empty_compatible_ranges_fail_safely():
    with pytest.raises(ValueError, match="mutually compatible"):
        analyze_decision(
            fixed_range("As", "Ad"), fixed_range("As", "Ad"),
            cards("2s", "7d", "9c", "Jh", "Qs"),
            100, 20, iterations=10,
        )


def test_raise_can_be_omitted_and_is_not_a_candidate():
    result = analyze_decision(
        fixed_range("As", "Ad"), fixed_range("Kh", "Kc"),
        cards("2s", "7d", "9c", "Jh", "Qs"),
        100, 25, iterations=10, seed=7,
    )
    assert result.raise_action is None


def test_board_duplicate_cards_are_rejected():
    with pytest.raises(ValueError, match="duplicate"):
        analyze_decision(
            fixed_range("As", "Ad"), fixed_range("Kh", "Kc"),
            cards("2s", "2s", "9c"), 100, 20, iterations=10,
        )
