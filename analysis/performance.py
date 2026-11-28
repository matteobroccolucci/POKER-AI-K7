"""Post-session poker performance statistics and bankroll curve."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
import math
from typing import Iterable


def _decimal(name: str, value: Decimal | int | float | str, *, positive: bool = False, allow_negative: bool = False) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int, float, str)):
        raise TypeError(f"{name} must be a Decimal, integer, float or decimal string")
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(f"{name} must be a valid decimal amount") from None
    if not result.is_finite():
        raise ValueError(f"{name} must be finite")
    if (result < 0 and not allow_negative) or (positive and result == 0):
        qualifier = 'positive' if positive else ('finite' if allow_negative else 'non-negative')
        raise ValueError(f"{name} must be {qualifier}")
    return result


def _aware_datetime(name: str, value: datetime) -> datetime:
    if not isinstance(value, datetime):
        raise TypeError(f"{name} must be a datetime")
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")
    return value


@dataclass(frozen=True)
class SessionPerformance:
    """Closed-session metrics entered or imported after play."""

    session_id: str
    stakes: str
    hands_played: int
    big_blind: Decimal
    profit_loss: Decimal
    total_buy_ins: Decimal
    duration_seconds: float
    ended_at: datetime

    def __post_init__(self) -> None:
        if not isinstance(self.session_id, str) or not self.session_id.strip():
            raise ValueError("session_id must be a non-empty string")
        if not isinstance(self.stakes, str) or not self.stakes.strip():
            raise ValueError("stakes must be a non-empty string")
        if isinstance(self.hands_played, bool) or not isinstance(self.hands_played, int):
            raise TypeError("hands_played must be an integer")
        if self.hands_played < 0:
            raise ValueError("hands_played must be non-negative")
        object.__setattr__(self, "big_blind", _decimal("big_blind", self.big_blind, positive=True))
        object.__setattr__(self, "profit_loss", _decimal("profit_loss", self.profit_loss, allow_negative=True))
        object.__setattr__(self, "total_buy_ins", _decimal("total_buy_ins", self.total_buy_ins))
        if isinstance(self.duration_seconds, bool) or not isinstance(self.duration_seconds, (int, float)):
            raise TypeError("duration_seconds must be a number")
        duration = float(self.duration_seconds)
        if not math.isfinite(duration) or duration < 0:
            raise ValueError("duration_seconds must be finite and non-negative")
        object.__setattr__(self, "duration_seconds", duration)
        _aware_datetime("ended_at", self.ended_at)


@dataclass(frozen=True)
class StakeStatistics:
    stakes: str
    sessions: int
    hands_played: int
    profit_loss: Decimal
    total_buy_ins: Decimal
    total_duration_seconds: float
    bb_per_100: Decimal | None
    roi_percent: Decimal | None
    profit_per_hour: Decimal | None


@dataclass(frozen=True)
class BankrollPoint:
    ended_at: datetime
    session_id: str
    bankroll: Decimal


@dataclass(frozen=True)
class PerformanceReport:
    sessions: int
    total_hands: int
    total_profit_loss: Decimal
    total_buy_ins: Decimal
    roi_percent: Decimal | None
    total_duration_seconds: float
    profit_per_hour: Decimal | None
    bb_per_100: Decimal | None
    bankroll_curve: tuple[BankrollPoint, ...]
    by_stakes: tuple[StakeStatistics, ...]


def analyze_performance(
    records: Iterable[SessionPerformance],
    initial_bankroll: Decimal | int | float | str,
) -> PerformanceReport:
    """Aggregate closed-session results; BB/100 is withheld across mixed stakes."""
    starting_bankroll = _decimal("initial_bankroll", initial_bankroll)
    if isinstance(records, (str, bytes)):
        raise TypeError("records must be an iterable of SessionPerformance objects")
    try:
        items = tuple(records)
    except TypeError:
        raise TypeError("records must be an iterable of SessionPerformance objects") from None
    if any(not isinstance(item, SessionPerformance) for item in items):
        raise TypeError("all records must be SessionPerformance objects")
    ids = [item.session_id for item in items]
    if len(ids) != len(set(ids)):
        raise ValueError("session_id values must be unique")

    total_profit = sum((item.profit_loss for item in items), Decimal("0"))
    total_buy_ins = sum((item.total_buy_ins for item in items), Decimal("0"))
    total_hands = sum(item.hands_played for item in items)
    total_duration = math.fsum(item.duration_seconds for item in items)
    roi = total_profit * Decimal("100") / total_buy_ins if total_buy_ins else None
    hourly = (
        total_profit * Decimal("3600") / Decimal(str(total_duration))
        if total_duration > 0 else None
    )

    distinct_blinds = {item.big_blind for item in items}
    bb_per_100 = (
        total_profit / next(iter(distinct_blinds)) * Decimal("100") / total_hands
        if total_hands > 0 and len(distinct_blinds) == 1 else None
    )

    grouped: dict[str, list[SessionPerformance]] = {}
    for item in items:
        grouped.setdefault(item.stakes, []).append(item)
    stake_stats = []
    for stakes in sorted(grouped):
        group = grouped[stakes]
        hands = sum(item.hands_played for item in group)
        profit = sum((item.profit_loss for item in group), Decimal("0"))
        buy_ins = sum((item.total_buy_ins for item in group), Decimal("0"))
        duration = math.fsum(item.duration_seconds for item in group)
        blinds = {item.big_blind for item in group}
        bb_rate = (
            profit / next(iter(blinds)) * Decimal("100") / hands
            if hands > 0 and len(blinds) == 1 else None
        )
        stake_stats.append(StakeStatistics(
            stakes=stakes,
            sessions=len(group),
            hands_played=hands,
            profit_loss=profit,
            total_buy_ins=buy_ins,
            total_duration_seconds=duration,
            bb_per_100=bb_rate,
            roi_percent=profit * Decimal("100") / buy_ins if buy_ins else None,
            profit_per_hour=(
                profit * Decimal("3600") / Decimal(str(duration))
                if duration > 0 else None
            ),
        ))

    bankroll = starting_bankroll
    curve = []
    for item in sorted(items, key=lambda value: (value.ended_at, value.session_id)):
        bankroll += item.profit_loss
        curve.append(BankrollPoint(item.ended_at, item.session_id, bankroll))

    return PerformanceReport(
        sessions=len(items),
        total_hands=total_hands,
        total_profit_loss=total_profit,
        total_buy_ins=total_buy_ins,
        roi_percent=roi,
        total_duration_seconds=total_duration,
        profit_per_hour=hourly,
        bb_per_100=bb_per_100,
        bankroll_curve=tuple(curve),
        by_stakes=tuple(stake_stats),
    )
