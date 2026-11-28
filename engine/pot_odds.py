"""Pot odds and incremental call expected value utilities."""
from dataclasses import dataclass
import math
from numbers import Real


@dataclass(frozen=True)
class PotOddsResult:
    """Immutable pot-odds calculation result."""

    pot: float
    call_amount: float
    final_pot: float
    required_equity: float
    pot_odds_ratio: float


def _validate_number(name: str, value: Real, *, allow_zero: bool = True) -> float:
    """Validate and normalize a finite, non-negative real number."""
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name} must be a real number")
    try:
        number = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} must be representable as a finite float") from exc
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    if number < 0 or (not allow_zero and number == 0):
        qualifier = "positive" if not allow_zero else "non-negative"
        raise ValueError(f"{name} must be {qualifier}")
    return number


def calculate_pot_odds(pot: Real, call_amount: Real) -> PotOddsResult:
    """Calculate break-even equity; pot is the amount already in the pot.

    The returned ratio is expressed as pot:call (for example, 2.0 means 2:1).
    Rake and other future costs are intentionally excluded.
    """
    pot_value = _validate_number("pot", pot)
    call_value = _validate_number("call_amount", call_amount, allow_zero=False)
    final_pot = pot_value + call_value
    if not math.isfinite(final_pot):
        raise OverflowError("pot + call_amount exceeds the finite float range")

    pot_odds_ratio = pot_value / call_value
    if not math.isfinite(pot_odds_ratio):
        raise OverflowError("pot-to-call ratio exceeds the finite float range")

    return PotOddsResult(
        pot=pot_value,
        call_amount=call_value,
        final_pot=final_pot,
        required_equity=call_value / final_pot,
        pot_odds_ratio=pot_odds_ratio,
    )


def calculate_call_ev(pot: Real, call_amount: Real, equity: Real) -> float:
    """Return incremental call EV, excluding sunk contributions and rake.

    EV = equity * (pot + call_amount) - call_amount.
    """
    odds = calculate_pot_odds(pot, call_amount)
    equity_value = _validate_number("equity", equity)
    if equity_value > 1:
        raise ValueError("equity must be between 0 and 1")
    return equity_value * odds.final_pot - odds.call_amount
