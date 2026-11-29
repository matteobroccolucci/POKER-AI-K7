"""Heuristic Bayesian-style opponent range conditioning for offline study.

Action likelihoods are explicit heuristic assumptions, not learned frequencies
or a calibrated population model.
"""
from __future__ import annotations

import math
from typing import Sequence

from engine.cards import Card, validate_cards
from engine.hand_evaluator import evaluate_hand
from engine.ranges import HandRange


ACTIONS = {"check", "bet", "call", "raise", "fold"}


def _strength_score(cards: tuple[Card, Card], board: tuple[Card, ...]) -> float:
    rank = evaluate_hand((*cards, *board))
    category = int(rank.category) / 9.0
    kicker = sum(rank.tiebreak[:5]) / (5.0 * 14.0 * 9.0)
    return max(0.0, min(1.0, 0.82 * category + 0.18 * kicker))


def action_likelihood(
    strength: float,
    action: str,
    *,
    aggression: float = 0.5,
) -> float:
    """Return a heuristic P(action | hand strength) in [0, 1]."""
    if isinstance(strength, bool) or not isinstance(strength, (int, float)):
        raise TypeError("strength must be a number")
    if not math.isfinite(strength) or not 0 <= strength <= 1:
        raise ValueError("strength must be between 0 and 1")
    if action not in ACTIONS:
        raise ValueError("unsupported action")
    if isinstance(aggression, bool) or not isinstance(aggression, (int, float)):
        raise TypeError("aggression must be a number")
    if not math.isfinite(aggression) or not 0 <= aggression <= 1:
        raise ValueError("aggression must be between 0 and 1")

    if action in {"bet", "raise"}:
        return min(1.0, 0.05 + strength * (0.55 + 0.4 * aggression))
    if action == "call":
        return 0.15 + 0.65 * strength
    if action == "check":
        return 0.85 - 0.55 * strength
    return 0.9 - 0.75 * strength


def condition_range_on_action(
    source: HandRange,
    board: Sequence[Card],
    action: str,
    *,
    aggression: float = 0.5,
) -> HandRange:
    """Return a posterior-like weighted range after an observed action.

    Each prior combo weight is multiplied by the heuristic action likelihood.
    Board-blocked combos are removed. Weights are not normalized, preserving
    relative posterior mass for subsequent Bayesian-style updates.
    """
    if not isinstance(source, HandRange):
        raise TypeError("source must be a HandRange")
    community = validate_cards(board)
    if len(community) not in (3, 4, 5):
        raise ValueError("board must contain flop, turn or river cards")
    if action not in ACTIONS:
        raise ValueError("unsupported action")
    result = HandRange()
    for combo in source.weighted_combos(community):
        strength = _strength_score(combo.cards, community)
        likelihood = action_likelihood(strength, action, aggression=aggression)
        posterior_weight = combo.weight * likelihood
        if posterior_weight > 0:
            result.add_combo(combo.cards, posterior_weight)
    if result.combo_count == 0:
        raise ValueError("conditioning removed all range combinations")
    return result
