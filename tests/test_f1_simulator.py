from decimal import Decimal

import pytest

from engine.cards import Card
from simulation.holdem import PlayerSpec, TableSimulator, simulate_hand


def players(*profiles, stack="100"):
    return [
        PlayerSpec(f"p{index}", stack, profile)
        for index, profile in enumerate(profiles)
    ]


def test_player_spec_validates_profile_stack_and_id():
    assert PlayerSpec("hero", "20.50").stack == Decimal("20.50")
    with pytest.raises(ValueError, match="profile"):
        PlayerSpec("x", 10, "unknown")
    with pytest.raises(ValueError, match="positive"):
        PlayerSpec("x", 0)
    with pytest.raises(TypeError, match="stack"):
        PlayerSpec("x", True)


def test_simulate_hand_is_seed_reproducible():
    table = players("balanced", "aggressive", "tight")
    first = simulate_hand(table, seed=77)
    second = simulate_hand(table, seed=77)
    assert first == second
    assert len(first.players) == 3
    assert len(first.board) in (0, 3, 4, 5)


def test_hand_cards_are_unique_and_board_has_valid_length():
    result = simulate_hand(players("balanced", "calling_station", "aggressive"), seed=5)
    all_cards = [card for item in result.players for card in item.hole_cards] + list(result.board)
    assert len(all_cards) == len(set(all_cards))
    assert len(result.board) in (0, 3, 4, 5)


def test_chips_are_conserved_and_outcome_net_sums_to_zero():
    result = simulate_hand(players("balanced", "aggressive", "tight"), seed=11)
    assert sum((item.ending_stack for item in result.players), Decimal("0")) == Decimal("300")
    assert sum((item.net for item in result.players), Decimal("0")) == Decimal("0")
    assert sum((item.payout for item in result.players), Decimal("0")) == result.pot


def test_winner_receives_pot_and_folded_players_cannot_win():
    result = simulate_hand(players("tight", "calling_station", "aggressive"), seed=31)
    assert result.winners
    for item in result.players:
        if item.folded:
            assert item.payout == 0
            assert item.player_id not in result.winners


def test_heads_up_blinds_and_hand():
    result = simulate_hand(players("balanced", "aggressive"), seed=8)
    blind_actions = [action for action in result.actions if "blind" in action.action]
    assert len(blind_actions) == 2
    assert result.hand_id == 1


def test_table_simulator_persists_stacks_and_hand_numbers():
    table = TableSimulator(players("balanced", "aggressive", "calling_station"), seed=123)
    first = table.play_hand()
    second = table.play_hand()
    assert first.hand_id == 1
    assert second.hand_id == 2
    assert sum(table.stacks.values(), Decimal("0")) == Decimal("300")


def test_table_simulator_stops_when_less_than_two_players_have_chips():
    table = TableSimulator(players("balanced", "aggressive"), seed=2)
    assert table.play(0) == ()
    with pytest.raises(ValueError, match="hands"):
        table.play(-1)
    with pytest.raises(TypeError, match="hands"):
        table.play(True)


@pytest.mark.parametrize("bad_count", [1, 10])
def test_table_size_bounds(bad_count):
    table = [PlayerSpec(f"p{i}", 10) for i in range(bad_count)]
    with pytest.raises(ValueError, match="between 2 and 9"):
        simulate_hand(table, seed=1)


def test_duplicate_ids_and_invalid_dealer_rejected():
    with pytest.raises(ValueError, match="unique"):
        simulate_hand([PlayerSpec("x", 10), PlayerSpec("x", 10)])
    with pytest.raises(ValueError, match="dealer_index"):
        simulate_hand(players("balanced", "tight"), dealer_index=4)


@pytest.mark.parametrize("sb,bb", [(0, 1), (2, 1), (-1, 1), (1, float("inf"))])
def test_invalid_blinds_rejected(sb, bb):
    with pytest.raises(ValueError, match="blinds"):
        simulate_hand(players("balanced", "tight"), small_blind=sb, big_blind=bb)


def test_all_in_blinds_and_folded_uncontested_hand():
    specs = [PlayerSpec("short", "0.5", "tight"), PlayerSpec("deep", "20", "aggressive")]
    result = simulate_hand(specs, small_blind="0.5", big_blind="1", seed=3)
    assert result.pot > 0
    assert result.winners


def test_table_rejects_play_if_only_one_active_stack():
    table = TableSimulator(players("balanced", "tight", stack="0.5"), seed=1)
    table._stacks["p1"] = Decimal("0")
    with pytest.raises(ValueError, match="at least two"):
        table.play_hand()


@pytest.mark.parametrize("seed", range(40))
def test_chip_conservation_across_seeded_multiway_hands(seed):
    specs = [
        PlayerSpec("a", "100", "balanced"),
        PlayerSpec("b", "75", "aggressive"),
        PlayerSpec("c", "125", "calling_station"),
        PlayerSpec("d", "50", "tight"),
    ]
    result = simulate_hand(specs, seed=seed, big_blind=1, small_blind="0.5")
    starting = sum((player.stack for player in specs), Decimal("0"))
    ending = sum((player.ending_stack for player in result.players), Decimal("0"))
    paid = sum((player.payout for player in result.players), Decimal("0"))
    assert ending == starting
    assert paid == result.pot
    assert sum((player.net for player in result.players), Decimal("0")) == 0


def test_table_simulator_exposes_defensive_stack_snapshot():
    table = TableSimulator(players("balanced", "tight"), seed=10)
    snapshot = table.stacks
    snapshot["p0"] = Decimal("999")
    assert table.stacks["p0"] == Decimal("100")
