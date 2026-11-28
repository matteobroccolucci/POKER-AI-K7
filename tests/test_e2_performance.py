from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from analysis.performance import (
    BankrollPoint,
    PerformanceReport,
    SessionPerformance,
    StakeStatistics,
    analyze_performance,
)


T0 = datetime(2026, 1, 1, 20, 0, tzinfo=timezone.utc)


def session(
    session_id="s1", stakes="NL10", hands=1000, bb="0.10",
    profit="20", buyins="10", duration=3600, ended=T0,
):
    return SessionPerformance(
        session_id, stakes, hands, Decimal(bb), Decimal(profit),
        Decimal(buyins), duration, ended,
    )


def test_single_stake_report_calculates_bb100_roi_hourly_and_curve():
    report = analyze_performance([session()], 100)
    assert report.sessions == 1
    assert report.total_hands == 1000
    assert report.total_profit_loss == Decimal("20")
    assert report.roi_percent == Decimal("200")
    assert report.profit_per_hour == Decimal("20")
    assert report.bb_per_100 == Decimal("20.0")
    assert report.bankroll_curve == (
        BankrollPoint(T0, "s1", Decimal("120")),
    )
    assert report.by_stakes[0].stakes == "NL10"
    assert report.by_stakes[0].bb_per_100 == Decimal("2.0")


def test_mixed_stakes_withhold_aggregate_bb100_but_group_each_stake():
    report = analyze_performance([
        session("a", "NL10", 1000, "0.10", "10", "20"),
        session("b", "NL25", 500, "0.25", "-5", "20",
                ended=T0 + timedelta(hours=1)),
    ], 200)
    assert report.bb_per_100 is None
    assert [(s.stakes, s.bb_per_100) for s in report.by_stakes] == [
        ("NL10", Decimal("10.0")),
        ("NL25", Decimal("-4.0")),
    ]
    assert report.total_profit_loss == Decimal("5")
    assert report.roi_percent == Decimal("12.5")


def test_bankroll_curve_is_chronological_even_if_input_is_not():
    later = session("z", profit="5", ended=T0 + timedelta(hours=2))
    earlier = session("a", profit="-3", ended=T0)
    report = analyze_performance([later, earlier], 50)
    assert [point.session_id for point in report.bankroll_curve] == ["a", "z"]
    assert [point.bankroll for point in report.bankroll_curve] == [
        Decimal("47"), Decimal("52")
    ]


def test_empty_report_and_zero_denominators_are_safe():
    report = analyze_performance([], 0)
    assert report.sessions == report.total_hands == 0
    assert report.roi_percent is None
    assert report.profit_per_hour is None
    assert report.bb_per_100 is None
    assert report.bankroll_curve == ()
    assert report.by_stakes == ()


def test_zero_hands_and_zero_duration_return_none_rates():
    report = analyze_performance([
        session(hands=0, duration=0, buyins="0")
    ], 100)
    assert report.bb_per_100 is None
    assert report.profit_per_hour is None
    assert report.roi_percent is None


def test_duplicate_session_ids_rejected():
    with pytest.raises(ValueError, match="unique"):
        analyze_performance([session(), session()], 100)


def test_non_performance_items_and_non_iterables_rejected():
    with pytest.raises(TypeError, match="all records"):
        analyze_performance([object()], 100)
    with pytest.raises(TypeError, match="iterable"):
        analyze_performance(3, 100)
    with pytest.raises(TypeError, match="iterable"):
        analyze_performance("not records", 100)


@pytest.mark.parametrize("bad", [True, -1, float("nan"), float("inf"), "x", None])
def test_invalid_initial_bankroll_rejected(bad):
    with pytest.raises((TypeError, ValueError)):
        analyze_performance([], bad)


@pytest.mark.parametrize("bad", [True, -1, float("nan"), float("inf"), "x", None])
def test_invalid_big_blind_rejected(bad):
    with pytest.raises((TypeError, ValueError)):
        SessionPerformance("s", "NL10", 100, bad, 1, 10, 10, T0)


@pytest.mark.parametrize("bad", [True, -1, float("nan"), float("inf"), "x", None])
def test_invalid_profit_loss_rejected(bad):
    with pytest.raises((TypeError, ValueError)):
        SessionPerformance("s", "NL10", 100, "0.10", bad, 10, 10, T0)


@pytest.mark.parametrize("bad", [True, -1, 1.5, "100", None])
def test_hands_must_be_nonnegative_integer(bad):
    with pytest.raises((TypeError, ValueError)):
        SessionPerformance("s", "NL10", bad, "0.10", 1, 10, 10, T0)


def test_naive_datetime_and_invalid_duration_rejected():
    with pytest.raises(ValueError, match="timezone-aware"):
        SessionPerformance("s", "NL10", 100, "0.10", 1, 10, 10, datetime(2026, 1, 1))
    with pytest.raises(ValueError, match="duration_seconds"):
        session(duration=float("nan"))


def test_same_stakes_with_inconsistent_big_blind_withholds_bb100():
    report = analyze_performance([
        session("a", "NL10", 1000, "0.10"),
        session("b", "NL10", 1000, "0.20"),
    ], 100)
    assert report.bb_per_100 is None
    assert report.by_stakes[0].bb_per_100 is None
