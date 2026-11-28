import pytest

from engine.cards import Card
from engine.equity import EquityResult, calculate_equity


def cards(*labels):
    return tuple(Card.from_string(label) for label in labels)


def test_river_equity_is_single_exact_outcome_for_winner():
    result = calculate_equity(
        cards("As", "Ad"),
        [cards("Kh", "Kc")],
        cards("2s", "7d", "9c", "Jh", "Qs"),
    )
    assert result == EquityResult(1, 0, 0, 1, 1.0)
    assert result.win_probability == 1.0
    assert result.tie_probability == 0.0
    assert result.loss_probability == 0.0


def test_river_equity_detects_loss():
    result = calculate_equity(
        cards("As", "Ad"),
        [cards("Kh", "Kc")],
        cards("2s", "7d", "9c", "Jh", "Ks"),
    )
    assert (result.wins, result.ties, result.losses, result.runouts) == (0, 0, 1, 1)
    assert result.equity == 0.0


def test_river_equity_splits_board_played_tie():
    result = calculate_equity(
        cards("2s", "3d"),
        [cards("4c", "5h")],
        cards("As", "Ks", "Qs", "Js", "Ts"),
    )
    assert (result.wins, result.ties, result.losses, result.runouts) == (0, 1, 0, 1)
    assert result.equity == 0.5


def test_turn_equity_enumerates_one_river():
    result = calculate_equity(
        cards("As", "Ad"),
        [cards("Kh", "Kc")],
        cards("2s", "7d", "9c", "Jh"),
    )
    assert result.runouts == 44
    assert result.wins + result.ties + result.losses == 44
    assert 0.0 <= result.equity <= 1.0


def test_flop_equity_enumerates_all_two_card_runouts():
    result = calculate_equity(
        cards("As", "Ad"),
        [cards("Kh", "Kc")],
        cards("2s", "7d", "9c"),
    )
    assert result.runouts == 990
    assert result.wins + result.ties + result.losses == 990
    assert 0.0 <= result.equity <= 1.0


def test_multiway_tie_shares_pot_equally_when_all_players_tie():
    result = calculate_equity(
        cards("2s", "3d"),
        [cards("4c", "5h"), cards("6c", "7h")],
        cards("As", "Ks", "Qs", "Js", "Ts"),
    )
    assert (result.wins, result.ties, result.losses) == (0, 1, 0)
    assert result.equity == pytest.approx(1 / 3)


def test_multiway_tie_only_splits_between_players_with_best_hand():
    result = calculate_equity(
        cards("As", "Ad"),
        [cards("Ah", "Ac"), cards("Kh", "Kd")],
        cards("2s", "3d", "4c", "5h", "9s"),
    )
    assert (result.wins, result.ties, result.losses) == (0, 1, 0)
    assert result.equity == 0.5


@pytest.mark.parametrize(
    "hero,opponents,board,error",
    [
        (cards("As"), [cards("Kh", "Kc")], cards("2s", "3d", "4c"), "two hole cards"),
        (cards("As", "Ad"), [], cards("2s", "3d", "4c"), "at least one opponent"),
        (cards("As", "Ad"), [cards("Kh")], cards("2s", "3d", "4c"), "exactly two"),
        (cards("As", "Ad"), [cards("As", "Kc")], cards("2s", "3d", "4c"), "duplicate"),
        (cards("As", "Ad"), [cards("Kh", "Kc")], cards("2s", "3d"), "board must contain"),
    ],
)
def test_invalid_inputs_are_rejected(hero, opponents, board, error):
    with pytest.raises(ValueError, match=error):
        calculate_equity(hero, opponents, board)


@pytest.mark.parametrize("limit", [0, -1])
def test_runout_limit_must_be_positive(limit):
    with pytest.raises(ValueError, match="max_runouts"):
        calculate_equity(
            cards("As", "Ad"), [cards("Kh", "Kc")],
            cards("2s", "7d", "9c", "Jh", "Qs"), max_runouts=limit,
        )


@pytest.mark.parametrize("limit", [True, 1.5, "10"])
def test_runout_limit_must_be_integer(limit):
    with pytest.raises(TypeError, match="max_runouts"):
        calculate_equity(
            cards("As", "Ad"), [cards("Kh", "Kc")],
            cards("2s", "7d", "9c", "Jh", "Qs"), max_runouts=limit,
        )


def test_preflop_exact_calculation_obeys_runout_guard():
    with pytest.raises(ValueError, match="requires"):
        calculate_equity(
            cards("As", "Ad"), [cards("Kh", "Kc")], (), max_runouts=100_000,
        )


def test_opponent_hands_argument_must_be_sequence():
    with pytest.raises(TypeError, match="sequence"):
        calculate_equity(
            cards("As", "Ad"), iter([cards("Kh", "Kc")]),
            cards("2s", "7d", "9c", "Jh", "Qs"),
        )
