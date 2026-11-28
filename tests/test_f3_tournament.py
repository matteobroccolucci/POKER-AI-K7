from decimal import Decimal

import pytest

from simulation.holdem import PlayerSpec, simulate_hand
from simulation.tournament import (
    BlindLevel,
    Tournament,
    calculate_icm,
)


def test_icm_equal_stacks_two_player_heads_up():
    result = calculate_icm({"A": 50, "B": 50}, [70, 30])
    assert result.as_dict() == {"A": Decimal("50"), "B": Decimal("50")}


def test_icm_expected_payout_tracks_stack_share_for_winner_take_all():
    result = calculate_icm({"big": 90, "short": 10}, [100])
    assert result.as_dict() == {
        "big": Decimal("90"),
        "short": Decimal("10"),
    }


def test_icm_three_players_expected_payouts_sum_to_prize_pool():
    result = calculate_icm(
        {"A": 50, "B": 30, "C": 20},
        [50, 30, 20],
    )
    assert sum(result.as_dict().values(), Decimal("0")) == Decimal("100")


def test_icm_rejects_invalid_stacks_and_payouts():
    with pytest.raises(ValueError, match="positive"):
        calculate_icm({"A": 0, "B": 10}, [100])
    with pytest.raises(ValueError, match="non-negative"):
        calculate_icm({"A": 10, "B": 10}, [-1])
    with pytest.raises(ValueError, match="18 players"):
        calculate_icm({str(i): 1 for i in range(19)}, [100])
    with pytest.raises(ValueError, match="cannot exceed"):
        calculate_icm({"A": 10, "B": 10}, [70, 20, 10])


def test_icm_rejects_boolean_and_nonfinite_numeric_inputs():
    with pytest.raises(TypeError):
        calculate_icm({"A": True, "B": 10}, [100])
    with pytest.raises(ValueError, match="finite"):
        calculate_icm({"A": float("inf"), "B": 10}, [100])


def test_ante_is_added_to_pot_without_counting_toward_street_call():
    result = simulate_hand(
        [PlayerSpec("A", 20, "aggressive"), PlayerSpec("B", 20, "balanced")],
        small_blind="0.5",
        big_blind=1,
        ante="0.25",
        seed=17,
    )
    assert sum((player.committed for player in result.players), Decimal("0")) == result.pot
    assert any(action.action == "ante" for action in result.actions)
    assert sum((player.ending_stack for player in result.players), Decimal("0")) == 40


def test_tournament_advances_blind_levels_after_configured_hand_count():
    tournament = Tournament(
        [PlayerSpec("A", 100), PlayerSpec("B", 100)],
        prize_pool=100,
        levels=[
            BlindLevel("0.5", 1, hands=1),
            BlindLevel(1, 2, ante="0.25", hands=5),
        ],
        seed=7,
    )
    assert tournament.current_level_index == 0
    tournament.play_hand()
    assert tournament.current_level_index == 1
    assert tournament.current_level.ante == Decimal("0.25")


def test_tournament_run_records_places_and_distributes_prize_pool():
    tournament = Tournament(
        [PlayerSpec("A", 2, "aggressive"), PlayerSpec("B", 2, "aggressive")],
        prize_pool=100,
        levels=[BlindLevel("0.5", 1, hands=2)],
        payout_percentages=("0.7", "0.3"),
        seed=2026,
    )
    result = tournament.run(max_hands=1000)
    assert result.hands_played >= 1
    assert [place for _, place in result.finish_order] == [1, 2]
    assert sum(result.payout_map().values(), Decimal("0")) == Decimal("100")
    assert len(result.final_stacks) == 2
    assert sum((stack for _, stack in result.final_stacks), Decimal("0")) == Decimal("4")


def test_tournament_rejects_invalid_prize_structure():
    players = [PlayerSpec("A", 10), PlayerSpec("B", 10)]
    level = [BlindLevel("0.5", 1)]
    with pytest.raises(ValueError, match="sum exactly to 1"):
        Tournament(players, prize_pool=100, levels=level, payout_percentages=(0.5,))
    with pytest.raises(ValueError, match="non-negative"):
        Tournament(players, prize_pool=-1, levels=level)
    with pytest.raises(ValueError, match="at least one"):
        Tournament(players, prize_pool=100, levels=[])


def test_tournament_rejects_play_after_completion_and_invalid_run_limit():
    tournament = Tournament(
        [PlayerSpec("A", 1), PlayerSpec("B", 1)],
        prize_pool=10,
        levels=[BlindLevel("0.5", 1)],
        seed=1,
    )
    result = tournament.run(max_hands=1000)
    with pytest.raises(ValueError, match="already complete"):
        tournament.play_hand()
    with pytest.raises(ValueError, match="positive"):
        tournament.run(max_hands=0)


def test_multitable_round_balances_ten_players_across_two_tables():
    players = [PlayerSpec(f"P{i}", 100, "balanced") for i in range(10)]
    tournament = Tournament(
        players,
        prize_pool=1000,
        levels=[BlindLevel("0.5", 1, hands=3)],
        payout_percentages=("0.5", "0.3", "0.2"),
        seed=81,
    )
    with pytest.raises(ValueError, match="play_round"):
        tournament.play_hand()
    results = tournament.play_round()
    assert len(results) == 2
    dealt_ids = [
        outcome.player_id
        for hand in results
        for outcome in hand.players
    ]
    assert sorted(dealt_ids) == sorted(player.player_id for player in players)
    assert all(2 <= len(hand.players) <= 9 for hand in results)
    assert sum(tournament.stacks.values(), Decimal("0")) == Decimal("1000")
    assert tournament.current_level_index == 0


def test_multitable_tournament_run_returns_total_hands_and_rounds():
    players = [
        PlayerSpec(f"P{i}", 2, "aggressive" if i % 2 else "balanced")
        for i in range(10)
    ]
    tournament = Tournament(
        players,
        prize_pool=100,
        levels=[BlindLevel("0.5", 1, ante="0.1", hands=2)],
        payout_percentages=("0.5", "0.3", "0.2"),
        seed=20261128,
    )
    result = tournament.run(max_hands=1000)
    assert result.rounds_played >= 1
    assert result.hands_played >= result.rounds_played
    assert len(result.finish_order) == 10
    assert [place for _, place in result.finish_order] == list(range(1, 11))
    assert sum(result.payout_map().values(), Decimal("0")) == Decimal("100")
    assert sum((stack for _, stack in result.final_stacks), Decimal("0")) == Decimal("20")


def test_public_simulation_package_exports_tournament_api():
    from simulation import BlindLevel as ExportedBlindLevel
    from simulation import Tournament as ExportedTournament
    from simulation import calculate_icm as exported_calculate_icm

    assert ExportedBlindLevel is BlindLevel
    assert ExportedTournament is Tournament
    assert exported_calculate_icm is calculate_icm
