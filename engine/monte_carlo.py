"""Monte Carlo Hold'em equity against randomly dealt opponents."""

from dataclasses import dataclass
import math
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
    confidence_method: str = "normal_approximation"
    stopping_reason: str = "fixed_iterations"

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
    decision_threshold: float | None = None,
    min_iterations: int = 500,
    batch_size: int = 250,
) -> MonteCarloResult:
    """Estimate pot-share equity with optional confidence-sequence stopping.

    With no decision_threshold, exactly `iterations` trials are run and the
    reported interval is the usual normal approximation.

    When decision_threshold is supplied, `iterations` is the maximum budget.
    Sampling checks occur in batches after min_iterations. Early stopping is
    allowed only when an anytime-valid Hoeffding confidence sequence lies
    wholly on one side of the threshold. The alpha-spending schedule
    confidence/(k*(k+1)) across look k makes the intervals simultaneous over
    repeated checks. If the interval still overlaps the threshold, the full
    budget is used. Adaptive runs report this conservative interval.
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
    if not math.isfinite(confidence) or not 0.0 < confidence < 1.0:
        raise ValueError("confidence must be between 0 and 1")

    adaptive = decision_threshold is not None
    if adaptive:
        if isinstance(decision_threshold, bool) or not isinstance(decision_threshold, (int, float)):
            raise TypeError("decision_threshold must be a number")
        if not math.isfinite(decision_threshold) or not 0.0 <= decision_threshold <= 1.0:
            raise ValueError("decision_threshold must be between 0 and 1")
        if isinstance(min_iterations, bool) or not isinstance(min_iterations, int):
            raise TypeError("min_iterations must be an integer")
        if not 1 <= min_iterations <= iterations:
            raise ValueError("min_iterations must be between 1 and iterations")
        if isinstance(batch_size, bool) or not isinstance(batch_size, int):
            raise TypeError("batch_size must be an integer")
        if batch_size <= 0:
            raise ValueError("batch_size must be positive")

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
    completed = 0
    look_count = 0
    stopping_reason = "fixed_iterations"
    adaptive_interval: tuple[float, float] | None = None

    while completed < iterations:
        batch_end = min(iterations, completed + (batch_size if adaptive else iterations))
        for trial in range(completed + 1, batch_end + 1):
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

            delta = share - share_sum / trial
            share_sum += share
            squared_deviation_sum += delta * (share - share_sum / trial)

        completed = batch_end
        if adaptive and completed >= min_iterations:
            look_count += 1
            mean = share_sum / completed
            alpha_at_look = confidence / (look_count * (look_count + 1))
            radius = math.sqrt(math.log(2.0 / alpha_at_look) / (2.0 * completed))
            adaptive_interval = (max(0.0, mean - radius), min(1.0, mean + radius))
            if adaptive_interval[1] < decision_threshold or adaptive_interval[0] > decision_threshold:
                stopping_reason = "confidence_separated"
                break

    equity = share_sum / completed
    if completed > 1:
        sample_variance = squared_deviation_sum / (completed - 1)
        standard_error = (sample_variance / completed) ** 0.5
    else:
        standard_error = 0.0

    if adaptive:
        if adaptive_interval is None:
            look_count += 1
            alpha_at_look = confidence / (look_count * (look_count + 1))
            radius = math.sqrt(math.log(2.0 / alpha_at_look) / (2.0 * completed))
            adaptive_interval = (max(0.0, equity - radius), min(1.0, equity + radius))
        interval = adaptive_interval
        method = "anytime_hoeffding"
    else:
        z_value = NormalDist().inv_cdf(0.5 + confidence / 2)
        margin = z_value * standard_error
        interval = (max(0.0, equity - margin), min(1.0, equity + margin))
        method = "normal_approximation"

    return MonteCarloResult(
        wins=wins,
        ties=ties,
        losses=losses,
        iterations=completed,
        equity=equity,
        standard_error=standard_error,
        confidence_interval=interval,
        seed=seed,
        confidence_method=method,
        stopping_reason=stopping_reason,
    )
