"""Counterfactual Regret Minimization research prototype for Kuhn Poker.

This tiny, fully enumerable game validates the CFR machinery. It is not a
Texas Hold'em solver and its strategy must not be transferred to Hold'em.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping


CARDS = ("J", "Q", "K")
ACTIONS = ("p", "b")
TERMINALS = {"pp", "bp", "bb", "pbp", "pbb"}


@dataclass(frozen=True)
class KuhnCFRResult:
    iterations: int
    player_zero_value: float
    average_strategy: tuple[tuple[str, tuple[float, float]], ...]

    def strategy_for(self, information_set: str) -> tuple[float, float]:
        for key, probabilities in self.average_strategy:
            if key == information_set:
                return probabilities
        raise KeyError(information_set)

    def as_dict(self) -> dict[str, tuple[float, float]]:
        return dict(self.average_strategy)


class _Node:
    def __init__(self) -> None:
        self.regret_sum = [0.0, 0.0]
        self.strategy_sum = [0.0, 0.0]

    def strategy(self, realization_weight: float) -> tuple[float, float]:
        positive = [max(0.0, value) for value in self.regret_sum]
        total = sum(positive)
        strategy = (
            (positive[0] / total, positive[1] / total)
            if total > 0 else (0.5, 0.5)
        )
        for index, probability in enumerate(strategy):
            self.strategy_sum[index] += realization_weight * probability
        return strategy

    def average_strategy(self) -> tuple[float, float]:
        total = sum(self.strategy_sum)
        if total <= 0:
            return (0.5, 0.5)
        return (self.strategy_sum[0] / total, self.strategy_sum[1] / total)


def _terminal_utility(cards: tuple[str, str], history: str) -> float | None:
    if history == "bp":
        return 1.0
    if history == "pbp":
        return -1.0
    if history in {"pp", "bb", "pbb"}:
        pot_net = 1.0 if history == "pp" else 2.0
        return pot_net if CARDS.index(cards[0]) > CARDS.index(cards[1]) else -pot_net
    return None


def train_kuhn_cfr(iterations: int = 100_000) -> KuhnCFRResult:
    """Train vanilla CFR over all six Kuhn Poker chance outcomes.

    Player 0's expected utility is measured in ante units. Each iteration
    visits every ordered deal exactly once, with regret matching and average
    strategy accumulation.
    """
    if isinstance(iterations, bool) or not isinstance(iterations, int):
        raise TypeError("iterations must be an integer")
    if not 1 <= iterations <= 2_000_000:
        raise ValueError("iterations must be between 1 and 2,000,000")
    nodes: dict[str, _Node] = {}

    def cfr(
        cards: tuple[str, str],
        history: str,
        reach_zero: float,
        reach_one: float,
    ) -> float:
        terminal = _terminal_utility(cards, history)
        if terminal is not None:
            return terminal
        player = len(history) % 2
        info = cards[player] + history
        node = nodes.setdefault(info, _Node())
        realization = reach_zero if player == 0 else reach_one
        strategy = node.strategy(realization)
        utilities = [0.0, 0.0]
        for action_index, action in enumerate(ACTIONS):
            next_history = history + action
            if player == 0:
                utilities[action_index] = cfr(
                    cards, next_history,
                    reach_zero * strategy[action_index], reach_one,
                )
            else:
                utilities[action_index] = cfr(
                    cards, next_history,
                    reach_zero, reach_one * strategy[action_index],
                )
        node_utility = sum(
            strategy[index] * utilities[index] for index in range(2)
        )
        opponent_reach = reach_one if player == 0 else reach_zero
        for index in range(2):
            # Utilities are expressed from player zero's perspective. CFR
            # regrets must use the acting player's own utility, so player
            # one's regret has the opposite sign.
            regret = (
                utilities[index] - node_utility
                if player == 0
                else node_utility - utilities[index]
            )
            node.regret_sum[index] += opponent_reach * regret
        return node_utility

    deals = tuple(
        (first, second)
        for first in CARDS
        for second in CARDS
        if first != second
    )
    total_value = 0.0
    for _ in range(iterations):
        for deal in deals:
            total_value += cfr(deal, "", 1.0, 1.0)

    average = tuple(
        (key, node.average_strategy())
        for key, node in sorted(nodes.items())
    )
    # Each iteration includes six equiprobable ordered deals.
    return KuhnCFRResult(
        iterations=iterations,
        player_zero_value=total_value / (iterations * len(deals)),
        average_strategy=average,
    )


def evaluate_kuhn_strategy(
    strategy: Mapping[str, tuple[float, float]],
) -> float:
    """Evaluate a supplied behavioral strategy when both players use it."""
    if not isinstance(strategy, Mapping):
        raise TypeError("strategy must be a mapping")
    normalized: dict[str, tuple[float, float]] = {}
    for key, probabilities in strategy.items():
        if not isinstance(key, str) or not isinstance(probabilities, (tuple, list)) or len(probabilities) != 2:
            raise ValueError("each information set needs two action probabilities")
        values = tuple(float(value) for value in probabilities)
        if any(value < 0 or value > 1 for value in values) or abs(sum(values) - 1.0) > 1e-8:
            raise ValueError("action probabilities must be in [0, 1] and sum to 1")
        normalized[key] = values

    def walk(cards: tuple[str, str], history: str) -> float:
        terminal = _terminal_utility(cards, history)
        if terminal is not None:
            return terminal
        player = len(history) % 2
        key = cards[player] + history
        if key not in normalized:
            raise ValueError(f"missing strategy for information set {key}")
        probabilities = normalized[key]
        return sum(
            probabilities[index] * walk(cards, history + action)
            for index, action in enumerate(ACTIONS)
        )

    deals = [(a, b) for a in CARDS for b in CARDS if a != b]
    return sum(walk(deal, "") for deal in deals) / len(deals)
