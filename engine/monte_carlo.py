"""Monte Carlo Hold'em equity against randomly dealt opponents."""

from dataclasses import dataclass
import random
from statistics import NormalDist
from typing import Sequence

from engine.cards import Card, SUITS, validate_cards
from engine.hand_evaluator import evaluate_hand_score


@dataclass(frozen=True)
class MonteCarloResult:
    """Monte Carlo outcome frequencies and estimated pot-share equity."""

    wins: int
    ties: int
    losses: int
    iterations: int
    equity: float
    standard_error: float
    confidence_interval: tuple[float, float]
    seed: int | None

    @property
    def win_probability(self) -> float:
        return self.wins / self.iterations

    @property
    def tie_probability(self) -> float:
        return self.ties / self.iterations

    @property
    def loss_probability(self) -> float:
        return self.losses / self.iterations


def calculate_monte_carlo_equity(
    hero_hole: Sequence[Card],
    board: Sequence[Card],
    *,
    opponent_count: int = 1,
    iterations: int = 10_000,
    seed: int | None = None,
    confidence: float = 0.95,
    max_iterations: int = 5_000_000,
) -> MonteCarloResult:
    """Estimate hero equity by dealing unknown opponent cards and board runouts.

    Each trial deals without replacement from the remaining 52-card deck.
    Equity is the hero's share of the pot on each trial, including fractional
    shares in ties. The reported interval is a normal-approximation interval
    based on the sample variance of those per-trial pot shares.
    """
    hero = validate_cards(hero_hole)
    community = validate_cards(board)
    if len(hero) != 2:
        raise ValueError("hero must have exactly two hole cards")
    if len(community) not in (0, 3, 4, 5):
        raise ValueError("board must contain 0, 3, 4 or 5 cards")

    if isinstance(opponent_count, bool) or not isinstance(opponent_count, int):
        raise TypeError("opponent_count must be an integer")
    if not 1 <= opponent_count <= 9:
        raise ValueError("opponent_count must be between 1 and 9")

    if isinstance(iterations, bool) or not isinstance(iterations, int):
        raise TypeError("iterations must be an integer")
    if iterations <= 0:
        raise ValueError("iterations must be positive")
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int):
        raise TypeError("max_iterations must be an integer")
    if max_iterations <= 0:
        raise ValueError("max_iterations must be positive")
    if iterations > max_iterations:
        raise ValueError("iterations exceeds max_iterations")

    if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
        raise TypeError("seed must be an integer or None")
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        raise TypeError("confidence must be a number")
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must be between 0 and 1")

    known = set(validate_cards((*hero, *community)))
    deck = tuple(
        Card(rank, suit)
        for suit in SUITS
        for rank in range(2, 15)
        if Card(rank, suit) not in known
    )
    missing_board = 5 - len(community)
    cards_needed = opponent_count * 2 + missing_board
    if cards_needed > len(deck):
        raise ValueError("not enough cards remaining for requested players")

    rng = random.Random(seed)
    wins = ties = losses = 0
    share_sum = 0.0
    squared_deviation_sum = 0.0

    for trial in range(1, iterations + 1):
        dealt = rng.sample(deck, cards_needed)
        opponents = [
            dealt[index:index + 2]
            for index in range(0, opponent_count * 2, 2)
        ]
        final_board = (*community, *dealt[opponent_count * 2:])
        hero_score = evaluate_hand_score((*hero, *final_board))
        opponent_scores = [
            evaluate_hand_score((*hole, *final_board)) for hole in opponents
        ]
        best_score = max((hero_score, *opponent_scores))

        if hero_score != best_score:
            losses += 1
            share = 0.0
        else:
            tied_opponents = sum(score == best_score for score in opponent_scores)
            if tied_opponents == 0:
                wins += 1
                share = 1.0
            else:
                ties += 1
                share = 1.0 / (tied_opponents + 1)

        # Welford's online update avoids retaining every trial's result.
        delta = share - share_sum / trial
        share_sum += share
        squared_deviation_sum += delta * (share - share_sum / trial)

    equity = share_sum / iterations
    if iterations > 1:
        sample_variance = squared_deviation_sum / (iterations - 1)
        standard_error = (sample_variance / iterations) ** 0.5
    else:
        standard_error = 0.0

    z_value = NormalDist().inv_cdf(0.5 + confidence / 2)
    margin = z_value * standard_error
    interval = (max(0.0, equity - margin), min(1.0, equity + margin))

    return MonteCarloResult(
        wins=wins,
        ties=ties,
        losses=losses,
        iterations=iterations,
        equity=equity,
        standard_error=standard_error,
        confidence_interval=interval,
        seed=seed,
    )
