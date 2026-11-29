import pytest

from engine.cards import Card
from training.ai_strategy import choose_ai_action
from training.decision_review import build_decision_review, render_decision_review_markdown


def _decision():
    return choose_ai_action(
        (Card(14, "s"), Card(13, "h")), (),
        pot=3, call_amount=0, stack=100, street_committed=0,
        current_bet=0, min_raise=2, can_raise=True,
        opponent_count=1, seed=3, position="BTN",
    )


def test_review_aggregates_actions_positions_and_rationales():
    decision = _decision()
    review = build_decision_review((decision, decision))
    assert review.decisions == 2
    assert review.position_counts == (("BTN", 2),)
    assert sum(count for _, count in review.action_counts) == 2
    markdown = render_decision_review_markdown(review)
    assert "AI decision review" in markdown
    assert decision.rationale in markdown


def test_review_handles_empty_sequence():
    review = build_decision_review(())
    assert review.decisions == 0
    assert review.mean_equity == 0
    assert "Decisions reviewed: 0" in render_decision_review_markdown(review)


def test_review_rejects_invalid_inputs():
    with pytest.raises(TypeError, match="sequence"):
        build_decision_review("not a sequence")
    with pytest.raises(TypeError, match="StrategyDecision"):
        build_decision_review((object(),))
    with pytest.raises(TypeError, match="DecisionReview"):
        render_decision_review_markdown(object())
