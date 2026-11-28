from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from analysis.session_manager import BankrollSummary, SessionManager


T0 = datetime(2026, 1, 1, 18, 0, tzinfo=timezone.utc)


def test_start_session_deducts_buy_in_and_records_metadata():
    manager = SessionManager("500.00")
    session = manager.start_session("s1", "Hold'em", "NL10", "10.00", started_at=T0)
    assert session.buy_ins == Decimal("10.00")
    assert session.is_closed is False
    assert session.profit_loss is None
    assert manager.bankroll == Decimal("490.00")


def test_rebuy_and_cashout_calculate_net_profit_and_bankroll():
    manager = SessionManager(500)
    manager.start_session("s1", "Hold'em", "NL10", 10, started_at=T0)
    manager.add_rebuy("s1", "5.50")
    closed = manager.close_session("s1", "22.25", ended_at=T0 + timedelta(hours=2))
    assert closed.buy_ins == Decimal("15.50")
    assert closed.rebuys == 1
    assert closed.profit_loss == Decimal("6.75")
    assert closed.duration_seconds == 7200
    assert manager.bankroll == Decimal("506.75")


def test_summary_aggregates_multiple_sessions_and_hourly_rate():
    manager = SessionManager(100)
    manager.start_session("a", "Hold'em", "NL10", 10, started_at=T0)
    manager.close_session("a", 15, ended_at=T0 + timedelta(hours=1))
    manager.start_session("b", "Hold'em", "NL25", 20, started_at=T0)
    manager.close_session("b", 10, ended_at=T0 + timedelta(hours=1))
    assert manager.summary() == BankrollSummary(
        initial_bankroll=Decimal("100"),
        current_bankroll=Decimal("95"),
        total_buy_ins=Decimal("30"),
        total_cash_out=Decimal("25"),
        net_profit=Decimal("-5"),
        session_count=2,
        closed_sessions=2,
        active_sessions=0,
        total_duration_seconds=7200,
        hourly_rate=Decimal("-2.5"),
    )


def test_active_session_is_excluded_from_realized_profit_but_buyin_deducted():
    manager = SessionManager(100)
    manager.start_session("a", "Hold'em", "NL10", 20, started_at=T0)
    summary = manager.summary()
    assert summary.current_bankroll == Decimal("80")
    assert summary.net_profit == Decimal("0")
    assert summary.active_sessions == 1
    assert summary.closed_sessions == 0


def test_zero_cashout_is_valid_and_records_full_loss():
    manager = SessionManager(100)
    manager.start_session("a", "Hold'em", "NL10", 10, started_at=T0)
    session = manager.close_session("a", 0, ended_at=T0 + timedelta(minutes=30))
    assert session.profit_loss == Decimal("-10")


def test_zero_initial_bankroll_valid_but_cannot_buy_in():
    manager = SessionManager(0)
    with pytest.raises(ValueError, match="available bankroll"):
        manager.start_session("a", "Hold'em", "NL10", 1)


def test_insufficient_bankroll_rejects_buyin_and_rebuy_without_mutation():
    manager = SessionManager(10)
    manager.start_session("a", "Hold'em", "NL10", 10, started_at=T0)
    with pytest.raises(ValueError, match="available bankroll"):
        manager.add_rebuy("a", 1)
    assert manager.get_session("a").buy_ins == Decimal("10")
    assert manager.bankroll == Decimal("0")


def test_duplicate_ids_and_unknown_ids_rejected():
    manager = SessionManager(100)
    manager.start_session("a", "Hold'em", "NL10", 10, started_at=T0)
    with pytest.raises(ValueError, match="duplicate"):
        manager.start_session("a", "Hold'em", "NL10", 10)
    with pytest.raises(KeyError, match="unknown"):
        manager.get_session("missing")


def test_cannot_rebuy_or_close_twice():
    manager = SessionManager(100)
    manager.start_session("a", "Hold'em", "NL10", 10, started_at=T0)
    manager.close_session("a", 12, ended_at=T0 + timedelta(hours=1))
    with pytest.raises(ValueError, match="already closed"):
        manager.add_rebuy("a", 1)
    with pytest.raises(ValueError, match="already closed"):
        manager.close_session("a", 12)


def test_end_before_start_rejected_without_closing_session():
    manager = SessionManager(100)
    manager.start_session("a", "Hold'em", "NL10", 10, started_at=T0)
    with pytest.raises(ValueError, match="earlier"):
        manager.close_session("a", 10, ended_at=T0 - timedelta(seconds=1))
    assert manager.get_session("a").is_closed is False


@pytest.mark.parametrize("bad", [True, -1, float("nan"), float("inf"), "abc", None])
def test_invalid_money_values_rejected(bad):
    with pytest.raises((TypeError, ValueError)):
        SessionManager(bad)


@pytest.mark.parametrize("bad", [True, -1, float("nan"), float("inf"), "x", None])
def test_invalid_buyin_values_rejected(bad):
    manager = SessionManager(100)
    with pytest.raises((TypeError, ValueError)):
        manager.start_session("a", "Hold'em", "NL10", bad, started_at=T0)


@pytest.mark.parametrize("bad", [True, -1, float("nan"), "x", None])
def test_invalid_rebuy_values_rejected(bad):
    manager = SessionManager(100)
    manager.start_session("a", "Hold'em", "NL10", 10, started_at=T0)
    with pytest.raises((TypeError, ValueError)):
        manager.add_rebuy("a", bad)


def test_timezone_naive_timestamps_rejected():
    manager = SessionManager(100)
    with pytest.raises(ValueError, match="timezone-aware"):
        manager.start_session("a", "Hold'em", "NL10", 10, started_at=datetime(2026, 1, 1))


def test_empty_game_and_stakes_rejected():
    manager = SessionManager(100)
    with pytest.raises(ValueError, match="game"):
        manager.start_session("a", " ", "NL10", 10)
    with pytest.raises(ValueError, match="stakes"):
        manager.start_session("b", "Hold'em", " ", 10)


def test_zero_duration_session_has_no_hourly_rate():
    manager = SessionManager(100)
    manager.start_session("a", "Hold'em", "NL10", 10, started_at=T0)
    manager.close_session("a", 12, ended_at=T0)
    assert manager.summary().hourly_rate is None


def test_sessions_returns_immutable_tuple_snapshot():
    manager = SessionManager(100)
    manager.start_session("a", "Hold'em", "NL10", 10, started_at=T0)
    sessions = manager.sessions()
    assert isinstance(sessions, tuple)
    assert len(sessions) == 1
