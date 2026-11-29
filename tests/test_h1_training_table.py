from decimal import Decimal

import pytest

from engine.cards import Card
from simulation.holdem import ActionRecord, HandResult, PlayerOutcome, PlayerSpec
from training.table import (
    TrainingSeat,
    TrainingTable,
    TrainingTableSnapshot,
    render_training_table_html,
)


def _players():
    return [
        PlayerSpec("hero", 100, "balanced"),
        PlayerSpec("villain", 100, "aggressive"),
        PlayerSpec("third", 100, "tight"),
    ]


def test_training_table_initial_snapshot_and_seat_stacks():
    table = TrainingTable(_players(), seed=17)
    snapshot = table.snapshot()
    assert snapshot.hands_played == 0
    assert snapshot.last_hand is None
    assert not snapshot.is_finished
    assert [seat.stack for seat in snapshot.seats] == [Decimal("100")] * 3


def test_next_hand_advances_and_preserves_chip_conservation():
    table = TrainingTable(_players(), seed=17)
    result = table.play_next_hand()
    snapshot = table.snapshot()
    assert result.hand_id == 1
    assert snapshot.hands_played == 1
    assert snapshot.last_hand == result
    assert sum((seat.stack for seat in snapshot.seats), Decimal("0")) == Decimal("300")


def test_seeded_tables_reproduce_hand_sequence_and_reset():
    first = TrainingTable(_players(), seed=21)
    second = TrainingTable(_players(), seed=21)
    expected = first.play_hands(5)
    assert expected == second.play_hands(5)
    first.reset()
    second.reset()
    assert first.play_hands(5) == expected


def test_reset_restores_stacks_and_hand_counter():
    table = TrainingTable(_players(), seed=4)
    table.play_hands(3)
    snapshot = table.reset()
    assert snapshot.hands_played == 0
    assert snapshot.last_hand is None
    assert [seat.stack for seat in snapshot.seats] == [Decimal("100")] * 3


def test_batch_validation_and_zero_batch():
    table = TrainingTable(_players(), seed=3)
    assert table.play_hands(0) == ()
    with pytest.raises(TypeError, match="integer"):
        table.play_hands(True)
    with pytest.raises(ValueError, match="non-negative"):
        table.play_hands(-1)
    with pytest.raises(ValueError, match="10000"):
        table.play_hands(10001)


def test_constructor_rejects_bad_player_sets_and_seed():
    with pytest.raises(ValueError, match="between 2 and 9"):
        TrainingTable([PlayerSpec("only", 10)])
    with pytest.raises(ValueError, match="unique"):
        TrainingTable([PlayerSpec("x", 10), PlayerSpec("x", 10)])
    with pytest.raises(TypeError, match="sequence"):
        TrainingTable("players")
    with pytest.raises(TypeError, match="seed"):
        TrainingTable(_players(), seed=True)
    with pytest.raises(ValueError, match="small_blind"):
        TrainingTable(_players(), small_blind=0)
    with pytest.raises(ValueError, match="cannot exceed"):
        TrainingTable(_players(), small_blind=2, big_blind=1)
    with pytest.raises(TypeError, match="small_blind"):
        TrainingTable(_players(), small_blind=True)


def test_renderer_before_first_hand_is_valid_and_safe():
    html = render_training_table_html(TrainingTable(_players()).snapshot())
    assert "<!doctype html>" in html
    assert "Premi" in html
    assert "In attesa della prima mano" in html


def test_renderer_escapes_player_ids_and_renders_showdown_cards():
    seats = (
        TrainingSeat("<img src=x>", "balanced", Decimal("110"), Decimal("100")),
        TrainingSeat("villain", "tight", Decimal("90"), Decimal("100")),
    )
    outcomes = (
        PlayerOutcome("<img src=x>", (Card.from_string("As"), Card.from_string("Kd")),
                      Decimal("100"), Decimal("110"), Decimal("10"), Decimal("20"),
                      Decimal("10"), False),
        PlayerOutcome("villain", (Card.from_string("Qc"), Card.from_string("Jh")),
                      Decimal("100"), Decimal("90"), Decimal("10"), Decimal("0"),
                      Decimal("-10"), False),
    )
    hand = HandResult(
        1, (Card.from_string("2c"), Card.from_string("3d"), Card.from_string("4h")),
        Decimal("20"), ("<img src=x>",), outcomes,
        (ActionRecord("<img src=x>", "river", "bet", Decimal("10")),), True,
    )
    html = render_training_table_html(TrainingTableSnapshot(1, seats, hand, False))
    assert "<img src=x>" not in html
    assert "&lt;img src=x&gt;" in html
    assert "As Kd" in html
    assert "Qc Jh" in html
    assert "Showdown" in html


def test_renderer_hides_hole_cards_when_no_showdown():
    seats = (TrainingSeat("hero", "balanced", Decimal("100"), Decimal("100")),)
    outcome = PlayerOutcome(
        "hero", (Card.from_string("As"), Card.from_string("Kd")),
        Decimal("100"), Decimal("100"), Decimal("0"), Decimal("0"), Decimal("0"), False,
    )
    hand = HandResult(1, (), Decimal("0"), (), (outcome,), (), False)
    html = render_training_table_html(TrainingTableSnapshot(1, seats, hand, False))
    assert "🂠 🂠" in html
    assert "As Kd" not in html


def test_renderer_rejects_wrong_snapshot_type():
    with pytest.raises(TypeError, match="TrainingTableSnapshot"):
        render_training_table_html(object())


def test_table_stops_when_simulation_is_finished(monkeypatch):
    table = TrainingTable(_players(), seed=2)
    monkeypatch.setattr(table, "snapshot", lambda: TrainingTableSnapshot(
        0, (), None, True
    ))
    with pytest.raises(RuntimeError, match="finished"):
        table.play_next_hand()
    assert table.play_hands(5) == ()



def test_renderer_keeps_folded_cards_hidden_even_when_hand_reaches_showdown():
    seats = (TrainingSeat("folded-player", "tight", Decimal("90"), Decimal("100")),)
    outcome = PlayerOutcome(
        "folded-player", (Card.from_string("As"), Card.from_string("Kd")),
        Decimal("100"), Decimal("90"), Decimal("10"), Decimal("0"), Decimal("-10"), True,
    )
    hand = HandResult(2, (), Decimal("10"), ("winner",), (outcome,), (), True)
    html = render_training_table_html(TrainingTableSnapshot(2, seats, hand, False))
    assert "🂠 🂠" in html
    assert "As Kd" not in html
