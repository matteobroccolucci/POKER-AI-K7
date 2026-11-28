from decimal import Decimal

import pytest

from engine.cards import Card
from simulation.holdem import (
    PlayerSpec,
    TableSimulator,
    _PlayerState,
    _award_pots,
)


def test_seeded_aggressive_table_generates_multiple_raises_and_conserves_chips():
    table = TableSimulator(
        [
            PlayerSpec("a", "100000", "aggressive"),
            PlayerSpec("b", "100000", "aggressive"),
            PlayerSpec("c", "100000", "aggressive"),
            PlayerSpec("d", "100000", "balanced"),
        ],
        seed=2026,
    )
    hands = table.play(100)
    raises_by_street = {}
    for hand in hands:
        for action in hand.actions:
            if action.action == "raise":
                raises_by_street[action.street] = raises_by_street.get(action.street, 0) + 1
    assert sum(raises_by_street.values()) > 0
    assert any(count >= 2 for count in raises_by_street.values())
    assert sum(table.stacks.values(), Decimal("0")) == Decimal("400000")


def test_side_pots_are_awarded_by_eligibility_at_each_contribution_level():
    board = tuple(Card.from_string(card) for card in ("2c", "3d", "4h", "5s", "9c"))
    specs = [
        PlayerSpec("short", 10),
        PlayerSpec("medium", 20),
        PlayerSpec("deep", 30),
    ]
    states = [
        _PlayerState(specs[0], Decimal("0"), tuple(map(Card.from_string, ("As", "Ad"))),
                     committed=Decimal("10")),
        _PlayerState(specs[1], Decimal("0"), tuple(map(Card.from_string, ("Ks", "Kd"))),
                     committed=Decimal("20")),
        _PlayerState(specs[2], Decimal("0"), tuple(map(Card.from_string, ("Qs", "Qd"))),
                     committed=Decimal("30")),
    ]
    winners = _award_pots(states, board)
    assert winners == ("short", "medium", "deep")
    assert [state.payout for state in states] == [
        Decimal("30"), Decimal("20"), Decimal("10")
    ]
    assert sum((state.payout for state in states), Decimal("0")) == Decimal("60")


def test_folded_player_is_never_eligible_for_side_pot():
    board = tuple(Card.from_string(card) for card in ("2c", "3d", "4h", "5s", "9c"))
    specs = [PlayerSpec("winner", 10), PlayerSpec("folded", 20), PlayerSpec("other", 20)]
    states = [
        _PlayerState(specs[0], Decimal("0"), tuple(map(Card.from_string, ("As", "Ad"))),
                     committed=Decimal("10")),
        _PlayerState(specs[1], Decimal("0"), tuple(map(Card.from_string, ("Ks", "Kd"))),
                     committed=Decimal("20"), folded=True),
        _PlayerState(specs[2], Decimal("0"), tuple(map(Card.from_string, ("Qs", "Qd"))),
                     committed=Decimal("20")),
    ]
    winners = _award_pots(states, board)
    assert "folded" not in winners
    assert states[1].payout == 0
    assert states[0].payout + states[2].payout == Decimal("50")


@pytest.mark.parametrize("seed", range(30))
def test_short_stacks_never_commit_more_than_their_starting_stack(seed):
    specs = [
        PlayerSpec("short", "1.25", "aggressive"),
        PlayerSpec("medium", "3.00", "balanced"),
        PlayerSpec("deep", "10.00", "calling_station"),
    ]
    table = TableSimulator(specs, small_blind="0.5", big_blind="1", seed=seed)
    result = table.play_hand()
    initial = {player.player_id: player.stack for player in specs}
    for outcome in result.players:
        assert outcome.committed <= initial[outcome.player_id]
        assert outcome.ending_stack >= 0
    assert sum((item.ending_stack for item in result.players), Decimal("0")) == Decimal("14.25")


def test_table_rejects_nonpositive_blinds_at_hand_execution():
    table = TableSimulator(
        [PlayerSpec("a", 10), PlayerSpec("b", 10)],
        small_blind=0,
        big_blind=1,
    )
    with pytest.raises(ValueError, match="blinds"):
        table.play_hand()
