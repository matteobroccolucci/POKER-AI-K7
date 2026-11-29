import pytest

from engine.cards import Card
from engine.solver import analyze_board_texture, analyze_spot
from engine.ranges import parse_range


def cards(*labels):
    return tuple(Card.from_string(label) for label in labels)


def test_analyze_spot_compares_check_and_multiple_bet_sizes():
    result = analyze_spot(
        cards("As", "Ah"), parse_range("KK, QQ, JJ"),
        cards("2s", "7d", "9c"),
        pot=10, bet_fractions=(0.5, 1.0),
        villain_fold_to_bet=0.3, iterations=400, seed=42,
    )
    assert result.equity.equity > 0.8
    assert {item.label for item in result.candidates} == {
        "check", "bet_0.5_pot", "bet_1_pot"
    }
    assert result.best_action.ev == max(item.ev for item in result.candidates)
    assert result.board_texture.texture.startswith("dry")


def test_facing_bet_compares_fold_and_call():
    result = analyze_spot(
        cards("As", "Ah"), parse_range("KK, QQ"),
        cards("2s", "7d", "9c", "Jh", "Qs"),
        pot=20, facing_bet=5, iterations=100, seed=7,
    )
    assert {item.label for item in result.candidates} == {"fold", "call"}
    assert result.equity.equity > 0.5
    assert result.best_action.label == "call"


def test_optional_range_equity_is_reported():
    result = analyze_spot(
        cards("As", "Ah"), parse_range("KK, QQ"),
        cards("2s", "7d", "9c"),
        pot=10, hero_range=parse_range("AA, KK, QQ"),
        iterations=200, seed=8,
    )
    assert result.range_equity is not None
    assert 0 <= result.range_equity.equity <= 1


def test_stack_caps_bet_size():
    result = analyze_spot(
        cards("As", "Ah"), parse_range("KK"),
        cards("2s", "7d", "9c"),
        pot=100, bet_fractions=(1.0,), stack=20,
        iterations=50, seed=9,
    )
    bet = next(item for item in result.candidates if item.label.startswith("bet_"))
    assert bet.sizing_amount == 20


def test_board_texture_classifies_monotone_paired_and_preflop():
    assert analyze_board_texture(()).texture == "preflop"
    monotone = analyze_board_texture(cards("As", "7s", "2s"))
    assert monotone.monotone
    paired = analyze_board_texture(cards("As", "Ad", "2c", "7h"))
    assert paired.paired
    assert paired.texture.startswith("paired")


def test_seeded_analysis_is_reproducible():
    args = (
        cards("As", "Ah"), parse_range("KK, QQ"),
        cards("2s", "7d", "9c"),
    )
    first = analyze_spot(*args, pot=10, iterations=500, seed=123)
    second = analyze_spot(*args, pot=10, iterations=500, seed=123)
    assert first == second


@pytest.mark.parametrize("fold", [-0.1, 1.1, float("nan")])
def test_invalid_fold_probability_is_rejected(fold):
    with pytest.raises(ValueError, match="villain_fold_to_bet"):
        analyze_spot(cards("As", "Ah"), parse_range("KK"),
                     cards("2s", "7d", "9c"), pot=10,
                     villain_fold_to_bet=fold, iterations=20)


def test_invalid_range_and_cards_are_rejected():
    with pytest.raises(TypeError, match="villain_range"):
        analyze_spot(cards("As", "Ah"), "KK", cards("2s", "7d", "9c"),
                     pot=10, iterations=20)
    with pytest.raises(ValueError, match="duplicate cards"):
        analyze_spot(cards("As", "Ah"), parse_range("KK"),
                     cards("As", "7d", "9c"), pot=10, iterations=20)


def test_incompatible_villain_range_is_rejected():
    from engine.ranges import HandRange
    blocked = HandRange()
    blocked.add_combo(cards("As", "Ah"))
    with pytest.raises(ValueError, match="compatible combos"):
        analyze_spot(cards("As", "Ah"), blocked,
                     cards("2s", "7d", "9c"), pot=10, iterations=20)


def test_invalid_bet_sizes_and_iteration_limits_are_rejected():
    with pytest.raises(ValueError, match="unique"):
        analyze_spot(cards("As", "Ah"), parse_range("KK"),
                     cards("2s", "7d", "9c"), pot=10,
                     bet_fractions=(0.5, 0.5), iterations=20)
    with pytest.raises(ValueError, match="positive integer"):
        analyze_spot(cards("As", "Ah"), parse_range("KK"),
                     cards("2s", "7d", "9c"), pot=10, iterations=0)
