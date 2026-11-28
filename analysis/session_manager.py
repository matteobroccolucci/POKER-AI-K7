"""Bankroll and session lifecycle management for offline poker tracking."""

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import math


def _money(name: str, value: Decimal | int | float | str, *, allow_zero: bool = True) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int, float, str)):
        raise TypeError(f"{name} must be a Decimal, integer, float or decimal string")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(f"{name} must be a valid decimal amount") from None
    if not amount.is_finite():
        raise ValueError(f"{name} must be finite")
    if amount < 0 or (not allow_zero and amount == 0):
        qualifier = "positive" if not allow_zero else "non-negative"
        raise ValueError(f"{name} must be {qualifier}")
    return amount


def _timestamp(name: str, value: datetime | None) -> datetime:
    if value is None:
        return datetime.now(timezone.utc)
    if not isinstance(value, datetime):
        raise TypeError(f"{name} must be a datetime")
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")
    return value


@dataclass(frozen=True)
class SessionSnapshot:
    session_id: str
    game: str
    stakes: str
    started_at: datetime
    ended_at: datetime | None
    buy_ins: Decimal
    cash_out: Decimal | None
    profit_loss: Decimal | None
    duration_seconds: float | None
    rebuys: int

    @property
    def is_closed(self) -> bool:
        return self.ended_at is not None


@dataclass(frozen=True)
class BankrollSummary:
    initial_bankroll: Decimal
    current_bankroll: Decimal
    total_buy_ins: Decimal
    total_cash_out: Decimal
    net_profit: Decimal
    session_count: int
    closed_sessions: int
    active_sessions: int
    total_duration_seconds: float
    hourly_rate: Decimal | None


@dataclass
class _Session:
    session_id: str
    game: str
    stakes: str
    started_at: datetime
    buy_ins: Decimal
    rebuys: int = 0
    ended_at: datetime | None = None
    cash_out: Decimal | None = None


class SessionManager:
    """Track buy-ins, rebuys, cash-outs and bankroll without live-site access."""

    def __init__(self, initial_bankroll: Decimal | int | float | str) -> None:
        self._initial_bankroll = _money("initial_bankroll", initial_bankroll)
        self._bankroll = self._initial_bankroll
        self._sessions: dict[str, _Session] = {}

    @property
    def bankroll(self) -> Decimal:
        return self._bankroll

    def start_session(
        self,
        session_id: str,
        game: str,
        stakes: str,
        buy_in: Decimal | int | float | str,
        *,
        started_at: datetime | None = None,
    ) -> SessionSnapshot:
        if not isinstance(session_id, str) or not session_id.strip():
            raise ValueError("session_id must be a non-empty string")
        if session_id in self._sessions:
            raise ValueError(f"duplicate session_id: {session_id}")
        if not isinstance(game, str) or not game.strip():
            raise ValueError("game must be a non-empty string")
        if not isinstance(stakes, str) or not stakes.strip():
            raise ValueError("stakes must be a non-empty string")
        amount = _money("buy_in", buy_in, allow_zero=False)
        if amount > self._bankroll:
            raise ValueError("buy_in exceeds available bankroll")
        start = _timestamp("started_at", started_at)
        self._sessions[session_id] = _Session(
            session_id=session_id,
            game=game.strip(),
            stakes=stakes.strip(),
            started_at=start,
            buy_ins=amount,
        )
        self._bankroll -= amount
        return self.get_session(session_id)

    def add_rebuy(
        self, session_id: str, amount: Decimal | int | float | str
    ) -> SessionSnapshot:
        session = self._get_active(session_id)
        rebuy = _money("rebuy", amount, allow_zero=False)
        if rebuy > self._bankroll:
            raise ValueError("rebuy exceeds available bankroll")
        session.buy_ins += rebuy
        session.rebuys += 1
        self._bankroll -= rebuy
        return self.get_session(session_id)

    def close_session(
        self,
        session_id: str,
        cash_out: Decimal | int | float | str,
        *,
        ended_at: datetime | None = None,
    ) -> SessionSnapshot:
        session = self._get_active(session_id)
        end = _timestamp("ended_at", ended_at)
        if end < session.started_at:
            raise ValueError("ended_at cannot be earlier than started_at")
        amount = _money("cash_out", cash_out)
        session.cash_out = amount
        session.ended_at = end
        self._bankroll += amount
        return self.get_session(session_id)

    def get_session(self, session_id: str) -> SessionSnapshot:
        session = self._sessions.get(session_id)
        if session is None:
            raise KeyError(f"unknown session_id: {session_id}")
        duration = (
            (session.ended_at - session.started_at).total_seconds()
            if session.ended_at is not None else None
        )
        return SessionSnapshot(
            session_id=session.session_id,
            game=session.game,
            stakes=session.stakes,
            started_at=session.started_at,
            ended_at=session.ended_at,
            buy_ins=session.buy_ins,
            cash_out=session.cash_out,
            profit_loss=(
                session.cash_out - session.buy_ins
                if session.cash_out is not None else None
            ),
            duration_seconds=duration,
            rebuys=session.rebuys,
        )

    def sessions(self) -> tuple[SessionSnapshot, ...]:
        return tuple(self.get_session(session_id) for session_id in self._sessions)

    def summary(self) -> BankrollSummary:
        snapshots = self.sessions()
        closed = [item for item in snapshots if item.is_closed]
        total_buy_ins = sum((item.buy_ins for item in snapshots), Decimal("0"))
        total_cash_out = sum(
            (item.cash_out for item in closed if item.cash_out is not None),
            Decimal("0"),
        )
        net_profit = sum(
            (item.profit_loss for item in closed if item.profit_loss is not None),
            Decimal("0"),
        )
        duration = math.fsum(
            item.duration_seconds for item in closed
            if item.duration_seconds is not None
        )
        hourly_rate = (
            net_profit * Decimal("3600") / Decimal(str(duration))
            if duration > 0 else None
        )
        return BankrollSummary(
            initial_bankroll=self._initial_bankroll,
            current_bankroll=self._bankroll,
            total_buy_ins=total_buy_ins,
            total_cash_out=total_cash_out,
            net_profit=net_profit,
            session_count=len(snapshots),
            closed_sessions=len(closed),
            active_sessions=len(snapshots) - len(closed),
            total_duration_seconds=duration,
            hourly_rate=hourly_rate,
        )

    def _get_active(self, session_id: str) -> _Session:
        if not isinstance(session_id, str):
            raise TypeError("session_id must be a string")
        session = self._sessions.get(session_id)
        if session is None:
            raise KeyError(f"unknown session_id: {session_id}")
        if session.ended_at is not None:
            raise ValueError(f"session is already closed: {session_id}")
        return session
