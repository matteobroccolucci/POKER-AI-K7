import pytest

from engine.cards import Card
from engine.monte_carlo import MonteCarloResult, calculate_monte_carlo_equity


def cards(*labels):
    return tuple(Card.from_string(label) for label in labels)


def test_seeded_runs_are_reproducible():
    args = (
        cards("As", "Ad"),
        cards("2s", "7d", "9c"),
    )
    first = calculate_monte_carlo_equity(*args, iterations=250, seed=1729)
    second = calculate_monte_carlo_equity(*args, iterations=250, seed=1729)
    assert first == second


def test_result_counts_sum_to_iterations():
    result = calculate_monte_carlo_equity(
        cards("As", "Ad"), cards("2s", "7d", "9c"),
        iterations=300, seed=7,
    )
    assert result.wins + result.ties + result.losses == 300
    assert result.iterations == 300
    assert 0.0 <= result.equity <= 1.0


def test_probabilities_sum_to_one():
    result = calculate_monte_carlo_equity(
        cards("As", "Ad"), cards("2s", "7d", "9c"),
        iterations=200, seed=8,
    )
    assert (
        result.win_probability
        + result.tie_probability
        + result.loss_probability
    ) == pytest.approx(1.0)


def test_board_royal_flush_always_produces_tie_equity():
    result = calculate_monte_carlo_equity(
        cards("2s", "3d"),
        cards("As", "Ks", "Qs", "Js", "Ts"),
        iterations=100, seed=9,
    )
    assert result.wins == 0
    assert result.ties == 100
    assert result.losses == 0
    assert result.equity == 0.5


def test_multiway_board_tie_shares_pot_among_all_players():
    result = calculate_monte_carlo_equity(
        cards("2s", "3d"),
        cards("As", "Ks", "Qs", "Js", "Ts"),
        opponent_count=3, iterations=100, seed=10,
    )
    assert result.wins == 0
    assert result.ties == 100
    assert result.losses == 0
    assert result.equity == pytest.approx(0.25)


def test_confidence_interval_contains_estimate_and_is_bounded():
    result = calculate_monte_carlo_equity(
        cards("As", "Ad"), cards("2s", "7d", "9c"),
        iterations=500, seed=11,
    )
    lower, upper = result.confidence_interval
    assert 0.0 <= lower <= result.equity <= upper <= 1.0
    assert result.standard_error >= 0.0


def test_single_iteration_has_zero_estimated_standard_error():
    result = calculate_monte_carlo_equity(
        cards("As", "Ad"), cards("2s", "7d", "9c"),
        iterations=1, seed=12,
    )
    assert result.standard_error == 0.0
    assert result.confidence_interval == (result.equity, result.equity)


@pytest.mark.parametrize(
    "hero,board,error",
    [
        (cards("As"), cards("2s", "3d", "4c"), "two hole cards"),
        (cards("As", "Ad"), cards("2s", "3d"), "board must contain"),
        (cards("As", "Ad"), cards("As", "3d", "4c"), "duplicate"),
    ],
)
def test_invalid_cards_are_rejected(hero, board, error):
    with pytest.raises(ValueError, match=error):
        calculate_monte_carlo_equity(hero, board, iterations=10)


@pytest.mark.parametrize("count", [0, -1, 10])
def test_opponent_count_range_is_enforced(count):
    with pytest.raises(ValueError, match="between 1 and 9"):
        calculate_monte_carlo_equity(
            cards("As", "Ad"), cards("2s", "3d", "4c"),
            opponent_count=count, iterations=10,
        )


@pytest.mark.parametrize("count", [True, 1.5, "2"])
def test_opponent_count_must_be_integer(count):
    with pytest.raises(TypeError, match="opponent_count"):
        calculate_monte_carlo_equity(
            cards("As", "Ad"), cards("2s", "3d", "4c"),
            opponent_count=count, iterations=10,
        )


@pytest.mark.parametrize("count", [0, -1])
def test_iterations_must_be_positive(count):
    with pytest.raises(ValueError, match="iterations"):
        calculate_monte_carlo_equity(
            cards("As", "Ad"), cards("2s", "3d", "4c"), iterations=count,
        )


@pytest.mark.parametrize("count", [True, 1.5, "100"])
def test_iterations_must_be_integer(count):
    with pytest.raises(TypeError, match="iterations"):
        calculate_monte_carlo_equity(
            cards("As", "Ad"), cards("2s", "3d", "4c"), iterations=count,
        )


def test_max_iterations_guard():
    with pytest.raises(ValueError, match="max_iterations"):
        calculate_monte_carlo_equity(
            cards("As", "Ad"), cards("2s", "3d", "4c"),
            iterations=11, max_iterations=10,
        )


def test_invalid_seed_rejected():
    with pytest.raises(TypeError, match="seed"):
        calculate_monte_carlo_equity(
            cards("As", "Ad"), cards("2s", "3d", "4c"),
            iterations=10, seed=True,
        )


@pytest.mark.parametrize("confidence", [0.0, 1.0, -0.5, 1.5])
def test_confidence_must_be_between_zero_and_one(confidence):
    with pytest.raises(ValueError, match="confidence"):
        calculate_monte_carlo_equity(
            cards("As", "Ad"), cards("2s", "3d", "4c"),
            iterations=10, confidence=confidence,
        )


def test_confidence_rejects_boolean_and_non_numeric_values():
    for confidence in (True, "0.95", None):
        with pytest.raises(TypeError, match="confidence"):
            calculate_monte_carlo_equity(
                cards("As", "Ad"), cards("2s", "3d", "4c"),
                iterations=10, confidence=confidence,
            )


def test_result_is_immutable():
    result = calculate_monte_carlo_equity(
        cards("As", "Ad"), cards("2s", "3d", "4c"),
        iterations=10, seed=13,
    )
    with pytest.raises((AttributeError, TypeError)):
        result.equity = 0.5
