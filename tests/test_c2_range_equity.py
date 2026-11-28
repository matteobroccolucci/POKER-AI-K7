import pytest

from engine.cards import Card
from engine.range_equity import RangeEquityResult, calculate_range_equity
from engine.ranges import HandRange, parse_range


def cards(*labels):
    return tuple(Card.from_string(label) for label in labels)


def fixed_range(*labels):
    result = HandRange()
    result.add_combo(cards(*labels))
    return result


def test_fixed_river_ranges_return_exact_win():
    result = calculate_range_equity(
        fixed_range("As", "Ad"),
        fixed_range("Kh", "Kc"),
        cards("2s", "7d", "9c", "Jh", "Qs"),
        iterations=50,
        seed=1,
    )
    assert result.wins == 50
    assert result.ties == result.losses == 0
    assert result.equity == 1.0


def test_fixed_river_ranges_return_exact_loss():
    result = calculate_range_equity(
        fixed_range("As", "Ad"),
        fixed_range("Kh", "Kc"),
        cards("2s", "7d", "9c", "Jh", "Ks"),
        iterations=50,
        seed=2,
    )
    assert result.losses == 50
    assert result.wins == result.ties == 0
    assert result.equity == 0.0


def test_board_played_royal_flush_is_always_a_tie():
    result = calculate_range_equity(
        parse_range("AA"),
        parse_range("KK"),
        cards("As", "Ks", "Qs", "Js", "Ts"),
        iterations=100,
        seed=3,
    )
    assert result.ties == 100
    assert result.equity == 0.5


def test_seeded_range_equity_is_reproducible():
    first = parse_range("AA, AKs, KQs@0.5")
    second = parse_range("QQ, AKo, QJs@0.75")
    board = cards("2s", "7d", "9c")
    a = calculate_range_equity(first, second, board, iterations=400, seed=1729)
    b = calculate_range_equity(first, second, board, iterations=400, seed=1729)
    assert a == b


def test_result_counts_and_probabilities_are_consistent():
    result = calculate_range_equity(
        parse_range("JJ+, AKs"),
        parse_range("TT, AQs+, KQs"),
        cards("2s", "7d", "9c"),
        iterations=500,
        seed=4,
    )
    assert result.wins + result.ties + result.losses == result.iterations
    assert (
        result.win_probability
        + result.tie_probability
        + result.loss_probability
    ) == pytest.approx(1.0)
    assert 0.0 <= result.equity <= 1.0


def test_blockers_remove_range_combos_before_pairing():
    first = parse_range("AKs")
    second = parse_range("QQ")
    result = calculate_range_equity(
        first, second, cards("As", "2d", "3c", "4h", "5s"),
        iterations=50, seed=5,
    )
    assert result.iterations == 50


def test_weights_change_joint_combo_sampling_and_result_is_bounded():
    first = parse_range("AA@0.1, KK@1")
    second = parse_range("QQ@1, JJ@0.2")
    result = calculate_range_equity(
        first, second, cards("2s", "7d", "9c", "Jh", "Qs"),
        iterations=200, seed=6,
    )
    assert 0.0 <= result.equity <= 1.0


def test_incompatible_ranges_are_rejected():
    first = fixed_range("As", "Ad")
    second = fixed_range("As", "Ad")
    with pytest.raises(ValueError, match="no mutually compatible"):
        calculate_range_equity(
            first, second, cards("2s", "7d", "9c", "Jh", "Qs"),
            iterations=10,
        )


def test_empty_range_is_rejected():
    with pytest.raises(ValueError, match="first range"):
        calculate_range_equity(
            HandRange(), parse_range("KK"), cards("2s", "7d", "9c", "Jh", "Qs"),
            iterations=10,
        )


def test_board_blockers_can_empty_a_range():
    with pytest.raises(ValueError, match="no combinations after board blockers"):
        calculate_range_equity(
            fixed_range("As", "Ad"), parse_range("KK"),
            cards("As", "2d", "3c", "4h", "5s"), iterations=10,
        )


@pytest.mark.parametrize("board", [
    cards("As"), cards("As", "Kd"), cards("As", "Kd", "Qc", "Jh", "2s", "3d"),
])
def test_invalid_board_lengths_are_rejected(board):
    with pytest.raises(ValueError, match="board must contain"):
        calculate_range_equity(parse_range("AA"), parse_range("KK"), board)


@pytest.mark.parametrize("iterations", [0, -1])
def test_iterations_must_be_positive(iterations):
    with pytest.raises(ValueError, match="iterations"):
        calculate_range_equity(
            parse_range("AA"), parse_range("KK"), cards("2s", "7d", "9c"),
            iterations=iterations,
        )


@pytest.mark.parametrize("iterations", [True, 1.5, "10"])
def test_iterations_must_be_integer(iterations):
    with pytest.raises(TypeError, match="iterations"):
        calculate_range_equity(
            parse_range("AA"), parse_range("KK"), cards("2s", "7d", "9c"),
            iterations=iterations,
        )


def test_iteration_guard():
    with pytest.raises(ValueError, match="max_iterations"):
        calculate_range_equity(
            parse_range("AA"), parse_range("KK"), cards("2s", "7d", "9c"),
            iterations=11, max_iterations=10,
        )


def test_invalid_seed_and_confidence_are_rejected():
    with pytest.raises(TypeError, match="seed"):
        calculate_range_equity(
            parse_range("AA"), parse_range("KK"), cards("2s", "7d", "9c"),
            iterations=10, seed=True,
        )
    for confidence in (0, 1, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="confidence"):
            calculate_range_equity(
                parse_range("AA"), parse_range("KK"), cards("2s", "7d", "9c"),
                iterations=10, confidence=confidence,
            )


def test_non_range_inputs_are_rejected():
    with pytest.raises(TypeError, match="first_range"):
        calculate_range_equity(
            "AA", parse_range("KK"), cards("2s", "7d", "9c"), iterations=10,
        )


def test_result_is_immutable():
    result = calculate_range_equity(
        parse_range("AA"), parse_range("KK"),
        cards("2s", "7d", "9c", "Jh", "Qs"), iterations=10, seed=7,
    )
    assert isinstance(result, RangeEquityResult)
    with pytest.raises((AttributeError, TypeError)):
        result.equity = 0.5
