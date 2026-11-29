import pytest

from engine.cards import Card
from engine.cfr_holdem_river import solve_river_cfr
from engine.ranges import HandRange, parse_range


def cards(*labels):
    return tuple(Card.from_string(label) for label in labels)


def test_river_cfr_returns_valid_strategies_and_exact_pair_count():
    board = cards("2s", "5d", "8c", "Jh", "Ks")
    p0 = HandRange()
    p1 = HandRange()
    p0.add_combo(cards("As", "Ah"))
    p1.add_combo(cards("Qs", "Qh"))
    result = solve_river_cfr(board, p0, p1, pot=10, bet_size=5, iterations=20)
    assert result.compatible_combo_pairs == 1
    assert result.iterations == 20
    assert result.strategies
    assert all(sum(item.probabilities) == pytest.approx(1.0) for item in result.strategies)
    assert all(0 <= p <= 1 for item in result.strategies for p in item.probabilities)
    assert "river-only" in result.assumptions[0]


def test_river_cfr_uses_weighted_ranges_and_blockers():
    board = cards("2s", "5d", "8c", "Jh", "Ks")
    p0 = parse_range("AA, QQ")
    p1 = parse_range("KK, JJ")
    result = solve_river_cfr(board, p0, p1, pot=12, bet_size=6, iterations=5)
    assert result.compatible_combo_pairs > 0
    assert result.compatible_combo_pairs < p0.combo_count * p1.combo_count


def test_river_cfr_rejects_bad_board_and_ranges():
    with pytest.raises(ValueError, match="exactly five"):
        solve_river_cfr(cards("2s", "5d", "8c"), parse_range("AA"), parse_range("KK"), pot=10, bet_size=5)
    with pytest.raises(TypeError, match="HandRange"):
        solve_river_cfr(cards("2s", "5d", "8c", "Jh", "Ks"), [], parse_range("KK"), pot=10, bet_size=5)


def test_river_cfr_enforces_computation_budget():
    with pytest.raises(ValueError, match="budget exceeded"):
        solve_river_cfr(
            cards("2s", "5d", "8c", "Jh", "Ks"),
            parse_range("AA, KK"), parse_range("QQ, JJ"),
            pot=10, bet_size=5, iterations=100,
            max_combo_iteration_work=1,
        )


def test_river_cfr_validates_numeric_inputs():
    board = cards("2s", "5d", "8c", "Jh", "Ks")
    with pytest.raises(ValueError):
        solve_river_cfr(board, parse_range("AA"), parse_range("KK"), pot=-1, bet_size=5)
    with pytest.raises(ValueError):
        solve_river_cfr(board, parse_range("AA"), parse_range("KK"), pot=10, bet_size=0)
    with pytest.raises(ValueError):
        solve_river_cfr(board, parse_range("AA"), parse_range("KK"), pot=10, bet_size=5, iterations=0)
