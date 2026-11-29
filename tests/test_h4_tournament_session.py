from decimal import Decimal

import pytest

from simulation.holdem import PlayerSpec
from simulation.tournament import BlindLevel
from training.tournament_session import TournamentTrainingSession


def _players(count=6, stack=100):
    profiles = ("balanced", "tight", "aggressive", "calling_station", "random")
    return [
        PlayerSpec("hero" if index == 0 else f"bot{index}", stack, profiles[index % len(profiles)])
        for index in range(count)
    ]


def test_sng_starts_with_antes_and_advances_blind_level_after_human_hand():
    session = TournamentTrainingSession(
        _players(6, 40),
        "hero",
        tournament_format="sng",
        prize_pool=120,
        payout_percentages=("0.5", "0.3", "0.2"),
        levels=[
            BlindLevel("0.5", 1, ante="0.1", hands=1),
            BlindLevel(1, 2, ante="0.25", hands=5),
        ],
        seed=31,
    )
    before = session.snapshot()
    assert before.status == "playing"
    assert before.table_sizes == (6,)
    assert before.ante == Decimal("0.1")
    assert sum(a.action == "ante" for a in before.human_table.actions) == 6
    assert before.human_table.current_actor == "hero"

    after = session.act("fold")
    assert after.status == "playing"
    assert after.round_number == 2
    assert after.level_index == 1
    assert after.big_blind == Decimal("2")
    assert sum(session.stacks.values(), Decimal("0")) == Decimal("240")


def test_mtt_balances_ten_players_and_simulates_other_table_each_round():
    session = TournamentTrainingSession(
        _players(10, 100),
        "hero",
        tournament_format="mtt",
        prize_pool=1000,
        payout_percentages=("0.5", "0.3", "0.2"),
        levels=[BlindLevel("0.5", 1, ante="0.1", hands=10)],
        seed=81,
    )
    before = session.snapshot()
    assert before.table_sizes == (5, 5)
    assert before.active_players == 10
    assert before.human_table.human_id == "hero"
    after = session.act("fold")
    assert after.round_number == 2
    assert after.table_sizes == (5, 5)
    assert after.active_players == 10
    assert sum(session.stacks.values(), Decimal("0")) == Decimal("1000")


def test_mtt_rebalances_tables_as_field_shrinks():
    session = TournamentTrainingSession(
        _players(10, 100),
        "hero",
        tournament_format="mtt",
        prize_pool=100,
        payout_percentages=("0.5", "0.3", "0.2"),
        levels=[BlindLevel("0.5", 1, hands=100)],
        seed=91,
    )
    # Rebalance deterministically after simulating three eliminations.
    session._stacks["bot7"] = Decimal("0")
    session._stacks["bot8"] = Decimal("0")
    session._stacks["bot9"] = Decimal("0")
    session._status = "eliminated"
    session._table = None
    groups = session._groups()
    assert tuple(map(len, groups)) == (7,)
    assert "hero" in groups[0]


def test_sng_rejects_fields_larger_than_one_table():
    with pytest.raises(ValueError, match="at most 9"):
        TournamentTrainingSession(_players(10), "hero", tournament_format="sng")


def test_invalid_tournament_configuration_is_rejected():
    with pytest.raises(ValueError, match="tournament_format"):
        TournamentTrainingSession(_players(6), "hero", tournament_format="spin")
    with pytest.raises(ValueError, match="sum exactly"):
        TournamentTrainingSession(
            _players(6), "hero", payout_percentages=("0.5", "0.3")
        )
    with pytest.raises(ValueError, match="human_id"):
        TournamentTrainingSession(_players(6), "missing")


def test_eliminated_human_can_finish_ai_only_tournament_without_invalid_seat():
    session = TournamentTrainingSession(
        _players(4, 10),
        "hero",
        tournament_format="sng",
        prize_pool=40,
        payout_percentages=("0.5", "0.3", "0.2"),
        levels=[BlindLevel("0.5", 1, hands=1)],
        seed=3,
    )
    session._stacks["hero"] = Decimal("0")
    session._record_eliminations({"hero": Decimal("10"), "bot1": Decimal("10"), "bot2": Decimal("10"), "bot3": Decimal("10")})
    session._status = "eliminated"
    session._table = None
    result = session.run_to_completion(max_rounds=2000)
    assert result.status == "complete"
    assert len(result.finish_order) == 4
    assert sum((value for _, value in result.payouts), Decimal("0")) == Decimal("40")
