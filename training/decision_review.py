"""Offline review and aggregation of AI decision explanations."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from training.ai_strategy import StrategyDecision


@dataclass(frozen=True)
class DecisionReview:
    decisions: int
    action_counts: tuple[tuple[str, int], ...]
    position_counts: tuple[tuple[str, int], ...]
    push_fold_decisions: int
    mean_equity: float
    mean_required_equity: float
    rationales: tuple[str, ...]


def build_decision_review(decisions: Sequence[StrategyDecision]) -> DecisionReview:
    """Aggregate a sequence of auditable AI decisions without hidden cards."""
    if not isinstance(decisions, Sequence) or isinstance(decisions, (str, bytes)):
        raise TypeError("decisions must be a sequence")
    if any(not isinstance(item, StrategyDecision) for item in decisions):
        raise TypeError("all decisions must be StrategyDecision instances")
    actions: dict[str, int] = {}
    positions: dict[str, int] = {}
    for item in decisions:
        actions[item.action] = actions.get(item.action, 0) + 1
        positions[item.position] = positions.get(item.position, 0) + 1
    count = len(decisions)
    return DecisionReview(
        decisions=count,
        action_counts=tuple(sorted(actions.items())),
        position_counts=tuple(sorted(positions.items())),
        push_fold_decisions=sum(item.push_fold for item in decisions),
        mean_equity=sum(item.equity for item in decisions) / count if count else 0.0,
        mean_required_equity=(
            sum(item.required_equity for item in decisions) / count if count else 0.0
        ),
        rationales=tuple(item.rationale for item in decisions),
    )


def render_decision_review_markdown(review: DecisionReview) -> str:
    """Render a concise offline study report."""
    if not isinstance(review, DecisionReview):
        raise TypeError("review must be a DecisionReview")
    lines = [
        "# AI decision review",
        "",
        f"- Decisions reviewed: {review.decisions}",
        f"- Push/fold decisions: {review.push_fold_decisions}",
        f"- Mean estimated equity: {review.mean_equity:.1%}",
        f"- Mean required equity: {review.mean_required_equity:.1%}",
        "",
        "## Action distribution",
        "",
    ]
    lines.extend(f"- {action}: {count}" for action, count in review.action_counts)
    lines.extend(["", "## Position distribution", ""])
    lines.extend(f"- {position}: {count}" for position, count in review.position_counts)
    lines.extend(["", "## Decision rationales", ""])
    lines.extend(f"{index}. {rationale}" for index, rationale in enumerate(review.rationales, 1))
    return "\n".join(lines)
