"""Offline decision analysis combining range equity, pot odds and EV."""

from dataclasses import dataclass
from typing import Literal, Sequence

from engine.cards import Card, validate_cards
from engine.ev import EVResult, calculate_call_ev, calculate_fold_ev, calculate_raise_ev
from engine.range_equity import RangeEquityResult, calculate_range_equity
from engine.ranges import HandRange


Decision = Literal["fold", "call", "raise"]


@dataclass(frozen=True)
class DecisionResult:
    """Equity estimate and incremental EV comparison for candidate actions."""

    equity: RangeEquityResult
    fold: EVResult
    call: EVResult
    raise_action: EVResult | None
    recommendation: Decision
    pot_odds: float
    required_equity: float


def analyze_decision(
    hero_range: HandRange,
    opponent_range: HandRange,
    board: Sequence[Card],
    pot: float,
    call_amount: float,
    *,
    raise_amount: float | None = None,
    opponent_fold_probability: float = 0.0,
    iterations: int = 50_000,
    seed: int | None = None,
    confidence: float = 0.95,
    rake_percent: float = 0.0,
    rake_cap: float = 0.0,
    max_iterations: int = 5_000_000,
) -> DecisionResult:
    """Analyze a fold/call and optional raise decision using weighted ranges.

    The calculation is for offline study and assumes a heads-up pot. Pot is
    the amount already in the middle before the hero calls; call_amount is
    the additional amount required to continue. Raise EV follows the
    simplified equal-effective-raise model documented by engine.ev.
    """
    if not isinstance(hero_range, HandRange):
        raise TypeError("hero_range must be a HandRange")
    if not isinstance(opponent_range, HandRange):
        raise TypeError("opponent_range must be a HandRange")
    community = validate_cards(board)

    equity_result = calculate_range_equity(
        hero_range,
        opponent_range,
        community,
        iterations=iterations,
        seed=seed,
        confidence=confidence,
        max_iterations=max_iterations,
    )
    fold_result = calculate_fold_ev()
    call_result = calculate_call_ev(
        pot,
        call_amount,
        equity_result.equity,
        rake_percent=rake_percent,
        rake_cap=rake_cap,
    )

    raise_result = None
    candidates = [fold_result, call_result]
    if raise_amount is not None:
        raise_result = calculate_raise_ev(
            pot,
            raise_amount,
            equity_result.equity,
            opponent_fold_probability,
            rake_percent=rake_percent,
            rake_cap=rake_cap,
        )
        candidates.append(raise_result)

    # Stable tie preference: fold, then call, then raise. This avoids
    # recommending extra variance when two actions have identical EV.
    priority = {"fold": 0, "call": 1, "raise": 2}
    best = max(candidates, key=lambda result: (result.ev, -priority[result.action]))
    total_pot_if_called = float(pot) + float(call_amount)
    pot_odds = float(call_amount) / total_pot_if_called
    required_equity = call_result.break_even_equity
    if required_equity is None:
        required_equity = 1.0

    return DecisionResult(
        equity=equity_result,
        fold=fold_result,
        call=call_result,
        raise_action=raise_result,
        recommendation=best.action,
        pot_odds=pot_odds,
        required_equity=required_equity,
    )
