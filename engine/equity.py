"""Exact Hold'em equity against known opponent hands over remaining runouts."""

from dataclasses import dataclass
from itertools import combinations
from math import comb
from typing import Sequence

from engine.cards import Card, SUITS, validate_cards
from engine.hand_evaluator import evaluate_hand


@dataclass(frozen=True)
class EquityResult:
    """Exact outcome counts and pot-share equity for the hero."""

    wins: int
    ties: int
    losses: int
    runouts: int
    equity: float

    @property
    def win_probability(self) -> float:
        return self.wins / self.runouts

    @property
    def tie_probability(self) -> float:
        return self.ties / self.runouts

    @property
    def loss_probability(self) -> float:
        return self.losses / self.runouts


def calculate_equity(
    hero_hole: Sequence[Card],
    opponent_hands: Sequence[Sequence[Card]],
    board: Sequence[Card],
    *,
    max_runouts: int = 100_000,
) -> EquityResult:
    """Enumerate all legal board completions against fully known opponents.

    Equity is the hero's expected fraction of the pot: an outright win is
    worth 1, a tie is split among the players sharing the best hand, and a
    loss is worth 0. This is exact enumeration, not Monte Carlo. Large
    preflop calculations are protected by the configurable runout limit.
    """
    hero = validate_cards(hero_hole)
    community = validate_cards(board)
    if len(hero) != 2:
        raise ValueError("hero must have exactly two hole cards")
    if len(community) not in (0, 3, 4, 5):
        raise ValueError("board must contain 0, 3, 4 or 5 cards")
    if isinstance(max_runouts, bool) or not isinstance(max_runouts, int):
        raise TypeError("max_runouts must be a positive integer")
    if max_runouts <= 0:
        raise ValueError("max_runouts must be a positive integer")
    if not isinstance(opponent_hands, Sequence) or isinstance(opponent_hands, (str, bytes)):
        raise TypeError("opponent_hands must be a sequence of two-card hands")

    opponents = tuple(validate_cards(hand) for hand in opponent_hands)
    if not opponents:
        raise ValueError("at least one opponent hand is required")
    if any(len(hand) != 2 for hand in opponents):
        raise ValueError("each opponent must have exactly two hole cards")

    known = validate_cards(
        (*hero, *community, *(card for hand in opponents for card in hand))
    )
    known_set = set(known)
    deck = tuple(
        Card(rank, suit)
        for suit in SUITS
        for rank in range(2, 15)
        if Card(rank, suit) not in known_set
    )
    missing = 5 - len(community)
    total_runouts = comb(len(deck), missing)
    if total_runouts > max_runouts:
        raise ValueError(
            f"exact calculation requires {total_runouts} runouts; "
            f"max_runouts is {max_runouts}"
        )

    wins = ties = losses = 0
    tie_share_total = 0.0
    for completion in combinations(deck, missing):
        final_board = (*community, *completion)
        hero_score = evaluate_hand((*hero, *final_board)).score
        opponent_scores = [
            evaluate_hand((*hand, *final_board)).score for hand in opponents
        ]
        best_score = max((hero_score, *opponent_scores))
        if hero_score != best_score:
            losses += 1
            continue

        tied_opponents = sum(score == best_score for score in opponent_scores)
        if tied_opponents == 0:
            wins += 1
        else:
            ties += 1
            tie_share_total += 1 / (tied_opponents + 1)

    equity = (wins + tie_share_total) / total_runouts
    return EquityResult(wins, ties, losses, total_runouts, equity)
