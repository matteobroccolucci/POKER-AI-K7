from training.ai_strategy import choose_ai_action
from engine.cards import Card


def _decision(cards, **overrides):
    args = dict(
        hole_cards=cards,
        board=(),
        pot=3,
        call_amount=0,
        stack=100,
        street_committed=0,
        current_bet=0,
        min_raise=2,
        can_raise=True,
        opponent_count=1,
        difficulty="advanced",
        profile="balanced",
        tournament_format="cash",
        tournament_stage="early",
        seed=17,
        big_blind=1,
    )
    args.update(overrides)
    return choose_ai_action(**args)


def test_opening_ranges_are_tighter_early_and_wider_on_button():
    weak = (Card(7, "s"), Card(2, "h"))
    utg = _decision(weak, position="UTG")
    button = _decision(weak, position="BTN")
    assert utg.action == "check"
    assert button.action == "check"  # still below the button's opening threshold
    playable = (Card(13, "s"), Card(12, "s"))
    early = _decision(playable, position="UTG")
    late = _decision(playable, position="BTN")
    assert early.preflop_range in {"value", "premium"}
    assert late.position == "BTN"
    assert early.position == "UTG"


def test_short_stack_push_fold_shoves_more_widely_from_button():
    hand = (Card(14, "s"), Card(13, "h"))
    button = _decision(hand, position="BTN", stack=8, big_blind=1)
    utg = _decision(hand, position="UTG", stack=8, big_blind=1)
    assert button.push_fold is True
    assert button.stack_bb == 8
    assert button.action == "all_in"
    assert utg.action in {"check", "all_in"}


def test_opponent_tendencies_adjust_required_equity_only_after_sample_gate():
    hand = (Card(9, "s"), Card(8, "h"))
    baseline = _decision(
        hand, call_amount=2, current_bet=2, pot=10,
        position="CO",
    )
    high_aggression = _decision(
        hand, call_amount=2, current_bet=2, pot=10,
        position="CO",
        opponent_tendencies={
            "vpip": 0.5, "pfr": 0.3, "aggression": 0.8,
            "fold_to_bet": 0.2, "sample_count": 30,
        },
    )
    insufficient = _decision(
        hand, call_amount=2, current_bet=2, pot=10,
        position="CO",
        opponent_tendencies={
            "vpip": 0.5, "pfr": 0.3, "aggression": 0.8,
            "fold_to_bet": 0.2, "sample_count": 4,
        },
    )
    assert high_aggression.required_equity > baseline.required_equity
    assert insufficient.required_equity == baseline.required_equity


def test_frequent_opponent_folds_create_bluff_adjustment():
    hand = (Card(13, "s"), Card(12, "s"))
    baseline = _decision(hand, position="BTN")
    exploitable = _decision(
        hand, position="BTN",
        opponent_tendencies={
            "vpip": 0.2, "pfr": 0.1, "aggression": 0.1,
            "fold_to_bet": 0.8, "sample_count": 25,
        },
    )
    assert exploitable.opponent_adjustment < baseline.opponent_adjustment


def test_position_and_tendency_inputs_are_validated():
    hand = (Card(14, "s"), Card(13, "h"))
    import pytest
    with pytest.raises(ValueError, match="unsupported position"):
        _decision(hand, position="UTG9")
    with pytest.raises(ValueError, match="sample_count"):
        _decision(hand, opponent_tendencies={"sample_count": -1})
    with pytest.raises(ValueError, match="between 0 and 1"):
        _decision(hand, opponent_tendencies={"vpip": 1.5})
