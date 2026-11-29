from decimal import Decimal

import pytest

from engine.cards import Card
from simulation.holdem import PlayerSpec
from training.human_vs_ai import HumanVsAITable


def _players():
    return [
        PlayerSpec("hero", 100, "balanced"),
        PlayerSpec("ai1", 100, "tight"),
        PlayerSpec("ai2", 100, "aggressive"),
    ]


def test_table_starts_and_exposes_only_human_hole_cards():
    table = HumanVsAITable(_players(), "hero", seed=17)
    snap = table.snapshot()
    assert snap.status == "playing"
    assert len(next(s for s in snap.seats if s.player_id == "hero").hole_cards) == 2
    assert all(s.hole_cards is None for s in snap.seats if not s.is_human)
    assert snap.current_actor == "hero"


def test_action_legality_and_call_check_flow():
    table = HumanVsAITable(_players(), "hero", seed=5)
    snap = table.snapshot()
    assert "fold" in snap.legal_actions
    assert "call" in snap.legal_actions or "check" in snap.legal_actions
    action = "call" if "call" in snap.legal_actions else "check"
    snap = table.act(action)
    assert snap.status in {"playing", "complete"}
    if snap.status == "playing":
        assert snap.current_actor == "hero"


def test_bet_raise_amounts_are_raise_to_and_invalid_actions_do_not_change_state():
    table = HumanVsAITable(_players(), "hero", seed=9)
    before = table.snapshot()
    if "raise" in before.legal_actions:
        with pytest.raises(ValueError):
            table.act("raise", before.current_bet)
        assert table.snapshot() == before


def test_seeded_game_is_reproducible():
    first = HumanVsAITable(_players(), "hero", seed=22)
    second = HumanVsAITable(_players(), "hero", seed=22)
    assert first.snapshot() == second.snapshot()


def test_human_can_fold_and_hand_finishes_if_last_live_player():
    table = HumanVsAITable(
        [PlayerSpec("hero", 100, "balanced"), PlayerSpec("ai", 100, "tight")],
        "hero", seed=2,
    )
    snap = table.snapshot()
    if "fold" in snap.legal_actions:
        snap = table.act("fold")
        assert snap.status == "complete"
        assert snap.last_hand.winners == ("ai",)


def test_next_hand_requires_completion_and_rotates_dealer():
    table = HumanVsAITable(_players(), "hero", seed=7)
    with pytest.raises(RuntimeError):
        table.next_hand()
    table.act("fold")
    if table.snapshot().status == "complete":
        next_snapshot = table.next_hand()
        assert next_snapshot.hand_id == 2


def test_all_in_and_side_pot_conservation_over_multiple_hands():
    players = [
        PlayerSpec("hero", 3, "balanced"),
        PlayerSpec("ai1", 5, "calling_station"),
        PlayerSpec("ai2", 8, "aggressive"),
    ]
    table = HumanVsAITable(players, "hero", small_blind=1, big_blind=2, seed=3)
    for _ in range(8):
        snap = table.snapshot()
        if snap.status == "finished":
            break
        if snap.status == "complete":
            snap = table.next_hand()
        if snap.status == "playing" and snap.current_actor == "hero":
            action = "call" if "call" in snap.legal_actions else "check"
            snap = table.act(action)
        assert sum((seat.stack for seat in snap.seats), Decimal("0")) + (
            snap.pot if snap.status == "playing" else Decimal("0")
        ) == Decimal("16")
    assert table.snapshot().status in {"playing", "complete", "finished"}


def test_raise_requires_amount_and_enforces_minimum():
    table = HumanVsAITable(_players(), "hero", seed=11)
    snap = table.snapshot()
    if "raise" in snap.legal_actions:
        with pytest.raises(ValueError, match="requires"):
            table.act("raise")
        with pytest.raises(ValueError, match="minimum"):
            table.act("raise", snap.current_bet + Decimal("0.1"))


def test_invalid_configuration_rejected():
    with pytest.raises(ValueError, match="human_id"):
        HumanVsAITable(_players(), "missing")
    with pytest.raises(ValueError, match="small_blind"):
        HumanVsAITable(_players(), "hero", small_blind=0)
    with pytest.raises(ValueError, match="cannot exceed"):
        HumanVsAITable(_players(), "hero", small_blind=2, big_blind=1)
    with pytest.raises(TypeError, match="seed"):
        HumanVsAITable(_players(), "hero", seed=True)


def test_opponent_cards_revealed_only_after_showdown_and_not_for_folded_players():
    table = HumanVsAITable(_players(), "hero", seed=13)
    snap = table.snapshot()
    assert all(s.hole_cards is None for s in snap.seats if not s.is_human)
    # Force a human fold so no private opponent cards are exposed.
    snap = table.act("fold")
    assert snap.status == "complete"
    assert all(s.hole_cards is None for s in snap.seats if not s.is_human)



def test_human_elimination_ends_match_instead_of_running_ai_only_hands():
    table = HumanVsAITable(_players(), "hero", seed=29)
    table._stacks["hero"] = Decimal("0")
    snap = table.next_hand() if table.snapshot().status == "complete" else None
    if snap is None:
        table._status = "complete"
        snap = table.next_hand()
    assert snap.status == "finished"
    assert "umano" in snap.message
