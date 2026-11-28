"""Expected-value calculations for common Hold'em decisions."""

from dataclasses import dataclass
import math
from typing import Literal


Action = Literal["fold", "call", "raise"]


def _finite_nonnegative(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a number")
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{name} must be finite and non-negative")
    return number


def _equity(value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError("equity must be a number")
    number = float(value)
    if not math.isfinite(number) or not 0.0 <= number <= 1.0:
        raise ValueError("equity must be finite and between 0 and 1")
    return number


@dataclass(frozen=True)
class EVResult:
    """Incremental expected value relative to the current decision point."""

    action: Action
    ev: float
    gross_ev: float
    rake: float
    break_even_equity: float | None


def calculate_call_ev(
    pot: float,
    call_amount: float,
    equity: float,
    *,
    rake_percent: float = 0.0,
    rake_cap: float = 0.0,
) -> EVResult:
    """Calculate incremental call EV; pot excludes the hero's uncalled call.

    The final pot if called is pot + call_amount. Rake is deducted from the
    gross pot only when the call wins or ties; the capped rake is modeled as
    a deterministic deduction from the final pot for a simplified estimate.
    """
    current_pot = _finite_nonnegative("pot", pot)
    call = _finite_nonnegative("call_amount", call_amount)
    hand_equity = _equity(equity)
    percent = _finite_nonnegative("rake_percent", rake_percent)
    cap = _finite_nonnegative("rake_cap", rake_cap)
    if call <= 0:
        raise ValueError("call_amount must be positive")
    if percent > 100:
        raise ValueError("rake_percent cannot exceed 100")

    final_pot = current_pot + call
    if not math.isfinite(final_pot):
        raise OverflowError("final pot exceeds finite numeric range")
    rake = min(final_pot * (percent / 100.0), cap) if cap > 0 else final_pot * (percent / 100.0)
    gross_ev = hand_equity * final_pot - call
    ev = gross_ev - hand_equity * rake
    if not all(math.isfinite(value) for value in (rake, gross_ev, ev)):
        raise OverflowError("EV calculation exceeds finite numeric range")
    net_pot = final_pot - rake
    break_even = call / net_pot if net_pot > 0 else None
    return EVResult("call", ev, gross_ev, rake, break_even)


def calculate_fold_ev() -> EVResult:
    """Fold has zero incremental EV at the current decision point."""
    return EVResult("fold", 0.0, 0.0, 0.0, None)


def calculate_raise_ev(
    pot: float,
    raise_amount: float,
    equity_when_called: float,
    fold_probability: float,
    *,
    rake_percent: float = 0.0,
    rake_cap: float = 0.0,
) -> EVResult:
    """Calculate a simplified raise EV with fold equity and called-pot equity.

    raise_amount is the hero's total additional investment from the current
    decision point. If villain folds, hero wins the existing pot. If called,
    the final pot is pot + 2*raise_amount and the hero's equity is
    equity_when_called. This model assumes equal effective raise sizes.
    """
    current_pot = _finite_nonnegative("pot", pot)
    raise_size = _finite_nonnegative("raise_amount", raise_amount)
    equity = _equity(equity_when_called)
    fold_prob = _equity(fold_probability)
    percent = _finite_nonnegative("rake_percent", rake_percent)
    cap = _finite_nonnegative("rake_cap", rake_cap)
    if raise_size <= 0:
        raise ValueError("raise_amount must be positive")
    if percent > 100:
        raise ValueError("rake_percent cannot exceed 100")

    called_pot = current_pot + 2.0 * raise_size
    if not math.isfinite(called_pot):
        raise OverflowError("called pot exceeds finite numeric range")
    rake = min(called_pot * (percent / 100.0), cap) if cap > 0 else called_pot * (percent / 100.0)
    called_ev = equity * (called_pot - rake) - raise_size
    fold_ev = current_pot
    ev = fold_prob * fold_ev + (1.0 - fold_prob) * called_ev
    gross_called_ev = equity * called_pot - raise_size
    gross_ev = fold_prob * fold_ev + (1.0 - fold_prob) * gross_called_ev
    break_even = raise_size / (called_pot - rake) if called_pot > rake else None
    if not all(math.isfinite(value) for value in (rake, called_ev, ev, gross_ev)):
        raise OverflowError("EV calculation exceeds finite numeric range")
    return EVResult("raise", ev, gross_ev, rake, break_even)


def compare_actions(*results: EVResult) -> tuple[EVResult, ...]:
    """Return candidate actions sorted from highest to lowest EV."""
    if not results:
        raise ValueError("at least one EV result is required")
    if any(not isinstance(result, EVResult) for result in results):
        raise TypeError("all candidates must be EVResult instances")
    return tuple(sorted(results, key=lambda result: result.ev, reverse=True))
