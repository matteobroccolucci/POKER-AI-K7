"""Monte Carlo equity between two weighted Hold'em hand ranges."""

from bisect import bisect_right
from dataclasses import dataclass
import math
import random
from statistics import NormalDist
from typing import Sequence

from engine.cards import Card, SUITS, validate_cards
from engine.hand_evaluator import evaluate_hand_score
from engine.ranges import HandRange, WeightedCombo


@dataclass(frozen=True)
class RangeEquityResult:
    """Estimated heads-up equity for the first range against the second."""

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


def _validate_simulation_parameters(
    iterations: int,
    seed: int | None,
    confidence: float,
    max_iterations: int,
) -> None:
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
        raise ValueError("confidence must be finite and between 0 and 1")


def _cumulative_weights(weights: Sequence[float]) -> tuple[list[float], float]:
    cumulative: list[float] = []
    total = 0.0
    for weight in weights:
        total += weight
        cumulative.append(total)
    return cumulative, total


def _prepare_joint_range(
    first_range: HandRange,
    second_range: HandRange,
    board: tuple[Card, ...],
) -> tuple[
    list[WeightedCombo],
    list[list[WeightedCombo]],
    list[list[float]],
    list[float],
    list[float],
    float,
]:
    first = list(first_range.weighted_combos(board))
    second = list(second_range.weighted_combos(board))
    if not first:
        raise ValueError("first range has no combinations after board blockers")
    if not second:
        raise ValueError("second range has no combinations after board blockers")

    # Retain only first-player combos with at least one compatible opponent
    # combo. Precompute row CDFs once; rebuilding weight lists inside every
    # Monte Carlo trial made sampling O(range_size) per draw.
    eligible_first: list[WeightedCombo] = []
    compatible_rows: list[list[WeightedCombo]] = []
    opponent_cdfs: list[list[float]] = []
    opponent_totals: list[float] = []
    joint_masses: list[float] = []

    for first_combo in first:
        first_cards = first_combo.cards
        compatible = [
            combo for combo in second
            if first_cards[0] not in combo.cards and first_cards[1] not in combo.cards
        ]
        if not compatible:
            continue
        row_cdf, opponent_total = _cumulative_weights(
            [combo.weight for combo in compatible]
        )
        joint_mass = first_combo.weight * opponent_total
        if joint_mass <= 0.0:
            continue
        eligible_first.append(first_combo)
        compatible_rows.append(compatible)
        opponent_cdfs.append(row_cdf)
        opponent_totals.append(opponent_total)
        joint_masses.append(joint_mass)

    if not eligible_first:
        raise ValueError("ranges have no mutually compatible combinations")
    joint_cdf, joint_total = _cumulative_weights(joint_masses)
    return (
        eligible_first, compatible_rows, opponent_cdfs,
        opponent_totals, joint_cdf, joint_total,
    )


def calculate_range_equity(
    first_range: HandRange,
    second_range: HandRange,
    board: Sequence[Card],
    *,
    iterations: int = 50_000,
    seed: int | None = None,
    confidence: float = 0.95,
    max_iterations: int = 5_000_000,
) -> RangeEquityResult:
    """Estimate first-range equity against second-range using weighted sampling.

    Compatible combo pairs are sampled proportionally to the product of their
    range weights. Cumulative distributions are prepared once, making each
    weighted draw O(log n) rather than rebuilding weight arrays per trial.
    Board cards block both ranges. Remaining community cards are dealt
    without replacement. This is a heads-up Monte Carlo estimate, not exact
    enumeration.
    """
    if not isinstance(first_range, HandRange):
        raise TypeError("first_range must be a HandRange")
    if not isinstance(second_range, HandRange):
        raise TypeError("second_range must be a HandRange")
    community = validate_cards(board)
    if len(community) not in (0, 3, 4, 5):
        raise ValueError("board must contain 0, 3, 4 or 5 cards")
    _validate_simulation_parameters(iterations, seed, confidence, max_iterations)

    (
        first, compatible_rows, opponent_cdfs,
        opponent_totals, joint_cdf, joint_total,
    ) = _prepare_joint_range(first_range, second_range, community)

    rng = random.Random(seed)
    known_board = set(community)
    deck = tuple(
        Card(rank, suit)
        for suit in SUITS
        for rank in range(2, 15)
        if Card(rank, suit) not in known_board
    )
    missing_board = 5 - len(community)

    wins = ties = losses = 0
    share_sum = 0.0
    squared_deviation_sum = 0.0

    for trial in range(1, iterations + 1):
        first_index = bisect_right(joint_cdf, rng.random() * joint_total)
        first_combo = first[first_index]
        opponent_options = compatible_rows[first_index]
        second_index = bisect_right(
            opponent_cdfs[first_index],
            rng.random() * opponent_totals[first_index],
        )
        second_combo = opponent_options[second_index]

        if missing_board:
            unavailable = set(first_combo.cards) | set(second_combo.cards) | known_board
            available_deck = [card for card in deck if card not in unavailable]
            runout = rng.sample(available_deck, missing_board)
            final_board = (*community, *runout)
        else:
            # River equity needs no runout or per-trial deck filtering.
            final_board = community

        first_score = evaluate_hand_score((*first_combo.cards, *final_board))
        second_score = evaluate_hand_score((*second_combo.cards, *final_board))

        if first_score > second_score:
            wins += 1
            share = 1.0
        elif first_score < second_score:
            losses += 1
            share = 0.0
        else:
            ties += 1
            share = 0.5

        delta = share - share_sum / trial
        share_sum += share
        squared_deviation_sum += delta * (share - share_sum / trial)

    equity = share_sum / iterations
    if iterations > 1:
        sample_variance = squared_deviation_sum / (iterations - 1)
        standard_error = math.sqrt(sample_variance / iterations)
    else:
        standard_error = 0.0

    z_value = NormalDist().inv_cdf(0.5 + confidence / 2)
    margin = z_value * standard_error
    interval = (max(0.0, equity - margin), min(1.0, equity + margin))

    return RangeEquityResult(
        wins=wins,
        ties=ties,
        losses=losses,
        iterations=iterations,
        equity=equity,
        standard_error=standard_error,
        confidence_interval=interval,
        seed=seed,
    )
