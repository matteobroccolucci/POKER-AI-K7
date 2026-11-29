"""Bounded heads-up river CFR+ abstraction for offline Hold'em study.

The model is a fixed five-card board with one bet size and a compact action
tree. It is not a full no-limit Hold'em solver or a multi-street game tree.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence

from engine.cards import Card, validate_cards
from engine.hand_evaluator import evaluate_hand_score
from engine.ranges import HandRange, WeightedCombo


@dataclass(frozen=True)
class CFRStrategy:
    player: int
    private_hand: tuple[str, str]
    history: str
    actions: tuple[str, str]
    probabilities: tuple[float, float]


@dataclass(frozen=True)
class RiverCFRResult:
    iterations: int
    compatible_combo_pairs: int
    game_value: float
    strategies: tuple[CFRStrategy, ...]
    assumptions: tuple[str, ...]

    def strategy_for(
        self, player: int, private_hand: Sequence[Card], history: str
    ) -> CFRStrategy:
        key = (player, tuple(sorted(map(str, private_hand))), history)
        for item in self.strategies:
            if (item.player, tuple(sorted(item.private_hand)), item.history) == key:
                return item
        raise KeyError(key)


class _InfoNode:
    __slots__ = ("regrets", "pending", "strategy_sum")

    def __init__(self) -> None:
        self.regrets = [0.0, 0.0]
        self.pending = [0.0, 0.0]
        self.strategy_sum = [0.0, 0.0]

    def current_strategy(self) -> tuple[float, float]:
        positive = (max(0.0, self.regrets[0]), max(0.0, self.regrets[1]))
        total = positive[0] + positive[1]
        return (positive[0] / total, positive[1] / total) if total else (0.5, 0.5)

    def add_average(self, strategy: tuple[float, float], weight: float) -> None:
        self.strategy_sum[0] += strategy[0] * weight
        self.strategy_sum[1] += strategy[1] * weight

    def average(self) -> tuple[float, float]:
        total = self.strategy_sum[0] + self.strategy_sum[1]
        if total <= 0:
            return (0.5, 0.5)
        return (self.strategy_sum[0] / total, self.strategy_sum[1] / total)


def _number(name: str, value: float, *, positive: bool = True) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a number")
    number = float(value)
    if not math.isfinite(number) or (number <= 0 if positive else number < 0):
        raise ValueError(f"{name} must be finite and {'positive' if positive else 'non-negative'}")
    return number


def _terminal_utility(
    history: str, winner: int | None, pot: float, bet: float
) -> float | None:
    if history == "BF":
        return pot / 2.0
    if history == "CBF":
        return -pot / 2.0
    if history in {"CC", "BC", "CBC"}:
        if winner is None or winner == 2:
            return 0.0
        magnitude = pot / 2.0 + (bet if history != "CC" else 0.0)
        return magnitude if winner == 0 else -magnitude
    return None


def solve_river_cfr(
    board: Sequence[Card],
    player_zero_range: HandRange,
    player_one_range: HandRange,
    *,
    pot: float,
    bet_size: float,
    iterations: int = 500,
    max_combo_iteration_work: int = 2_000_000,
) -> RiverCFRResult:
    """Compute average strategies in a bounded two-player river abstraction.

    Action tree:
      P0 check/bet; after check P1 check/bet; after bet P1 fold/call;
      after check-bet P0 fold/call.

    All compatible weighted private-hand pairs are enumerated as chance
    outcomes. CFR+ clips cumulative counterfactual regrets at zero after each
    full chance iteration and uses linearly weighted average strategies.
    """
    community = validate_cards(board)
    if len(community) != 5:
        raise ValueError("river CFR requires exactly five board cards")
    if not isinstance(player_zero_range, HandRange) or not isinstance(player_one_range, HandRange):
        raise TypeError("both player ranges must be HandRange instances")
    pot_value = _number("pot", pot, positive=False)
    bet_value = _number("bet_size", bet_size)
    if isinstance(iterations, bool) or not isinstance(iterations, int):
        raise TypeError("iterations must be an integer")
    if not 1 <= iterations <= 20_000:
        raise ValueError("iterations must be between 1 and 20,000")
    if isinstance(max_combo_iteration_work, bool) or not isinstance(max_combo_iteration_work, int):
        raise TypeError("max_combo_iteration_work must be an integer")
    if max_combo_iteration_work < 1:
        raise ValueError("max_combo_iteration_work must be positive")

    zero = player_zero_range.weighted_combos(community)
    one = player_one_range.weighted_combos(community)
    # Bound pair construction before allocating/evaluating the full Cartesian
    # product. This makes broad ranges fail quickly instead of doing expensive
    # hand evaluation only to reject the request afterward.
    max_pairs = max_combo_iteration_work // iterations
    if max_pairs < 1:
        raise ValueError(
            "combo-pair × iteration budget exceeded; narrow ranges or reduce iterations"
        )

    # A hand's river rank depends only on that combo and the fixed board.
    # Cache it once per combo instead of re-evaluating it for every opponent
    # pairing (which otherwise multiplies evaluator work by range size).
    zero_scores = {
        combo.cards: evaluate_hand_score((*combo.cards, *community))
        for combo in zero
    }
    one_scores = {
        combo.cards: evaluate_hand_score((*combo.cards, *community))
        for combo in one
    }

    pairs: list[tuple[WeightedCombo, WeightedCombo, float, int]] = []
    total_weight = 0.0
    for first in zero:
        first_cards = first.cards
        for second in one:
            second_cards = second.cards
            if first_cards[0] in second_cards or first_cards[1] in second_cards:
                continue
            weight = first.weight * second.weight
            if weight <= 0:
                continue
            if len(pairs) >= max_pairs:
                raise ValueError(
                    "combo-pair × iteration budget exceeded; narrow ranges or reduce iterations"
                )
            score_zero = zero_scores[first_cards]
            score_one = one_scores[second_cards]
            winner = 0 if score_zero > score_one else 1 if score_one > score_zero else 2
            pairs.append((first, second, weight, winner))
            total_weight += weight
    if not pairs:
        raise ValueError("ranges have no compatible combinations on this board")
    pairs = [
        (first, second, weight / total_weight, winner)
        for first, second, weight, winner in pairs
    ]

    action_map = {
        "": ("check", "bet"),
        "C": ("check", "bet"),
        "B": ("fold", "call"),
        "CB": ("fold", "call"),
    }
    nodes: dict[tuple[int, tuple[Card, Card], str], _InfoNode] = {}

    def walk(
        first: WeightedCombo,
        second: WeightedCombo,
        chance: float,
        winner: int,
        history: str,
        reach_zero: float,
        reach_one: float,
        iteration_weight: float,
    ) -> float:
        terminal = _terminal_utility(history, winner, pot_value, bet_value)
        if terminal is not None:
            return terminal
        player = len(history) % 2
        combo = first.cards if player == 0 else second.cards
        key = (player, combo, history)
        node = nodes.setdefault(key, _InfoNode())
        strategy = node.current_strategy()
        own_reach = reach_zero if player == 0 else reach_one
        node.add_average(strategy, chance * own_reach * iteration_weight)
        actions = action_map[history]
        child_values = []
        for index, action in enumerate(actions):
            next_history = history + ("C" if action == "check" else
                                      "B" if action == "bet" else
                                      "F" if action == "fold" else "C")
            # At a bet-response node, call terminates at showdown; the
            # terminal labels distinguish the two betting sequences.
            if history == "B" and action == "call":
                next_history = "BC"
            elif history == "CB" and action == "call":
                next_history = "CBC"
            child_values.append(walk(
                first, second, chance, winner, next_history,
                reach_zero * strategy[index] if player == 0 else reach_zero,
                reach_one * strategy[index] if player == 1 else reach_one,
                iteration_weight,
            ))
        node_value = strategy[0] * child_values[0] + strategy[1] * child_values[1]
        opponent_reach = reach_one if player == 0 else reach_zero
        for index in range(2):
            regret = child_values[index] - node_value
            if player == 1:
                regret = -regret
            node.pending[index] += chance * opponent_reach * regret
        return node_value

    # CFR+ updates regrets only after a complete chance iteration so every
    # deal in that iteration uses the same regret-matched strategy profile.
    game_value = 0.0
    for iteration in range(1, iterations + 1):
        iteration_value = 0.0
        for first, second, chance, winner in pairs:
            utility = walk(
                first, second, chance, winner, "", 1.0, 1.0, float(iteration)
            )
            # The root value must be the expectation over the normalized
            # chance distribution, not the unweighted sum over combo pairs.
            iteration_value += chance * utility
        game_value += iteration_value
        for node in nodes.values():
            node.regrets[0] = max(0.0, node.regrets[0] + node.pending[0])
            node.regrets[1] = max(0.0, node.regrets[1] + node.pending[1])
            node.pending[0] = 0.0
            node.pending[1] = 0.0

    strategies = []
    for (player, combo, history), node in sorted(
        nodes.items(), key=lambda item: (item[0][0], tuple(map(str, item[0][1])), item[0][2])
    ):
        strategies.append(CFRStrategy(
            player=player,
            private_hand=tuple(map(str, combo)),
            history=history,
            actions=action_map[history],
            probabilities=node.average(),
        ))
    return RiverCFRResult(
        iterations=iterations,
        compatible_combo_pairs=len(pairs),
        game_value=game_value / iterations,
        strategies=tuple(strategies),
        assumptions=(
            "Heads-up river-only abstraction on a fixed five-card board.",
            "One fixed bet size; no raises, all-ins, multiple sizings or future streets.",
            "Exact enumeration of compatible weighted private-hand pairs.",
            "CFR+ regret clipping and linearly weighted average strategy.",
            "Game value is centered zero-sum utility in chips, not tournament payout EV.",
        ),
    )
