from datetime import datetime, timezone, timedelta
from decimal import Decimal
import pytest

from analysis.performance import SessionPerformance
from analysis.poker_coach import CoachReport
from analysis.poker_report import generate_poker_report

BASE = datetime(2026, 11, 20, 20, tzinfo=timezone.utc)

def _session(session_id, *, profit, hours=2, hands=1000, stakes="NL10", blind="0.10", day=0):
    return SessionPerformance(
        session_id=session_id, stakes=stakes, hands_played=hands,
        big_blind=Decimal(blind), profit_loss=Decimal(profit),
        total_buy_ins=Decimal("100"), duration_seconds=hours * 3600,
        ended_at=BASE + timedelta(days=day),
    )

def test_generates_structured_report_and_markdown():
    records = [_session("s1", profit="10", day=0), _session("s2", profit="-5", day=1)]
    report = generate_poker_report(records, "500")
    assert report.performance.sessions == 2
    assert report.performance.total_hands == 2000
    assert report.performance.total_profit_loss == Decimal("5")
    assert len(report.sessions) == 2
    assert report.comparison.latest_session_id == "s2"
    assert report.comparison.profit_change == Decimal("-15")
    assert "# Poker AI K7" in report.markdown
    assert "Risultati per limite" in report.markdown
    assert "Confronto ultime due sessioni" in report.markdown

def test_sessions_are_sorted_chronologically_and_recent_limit_applies():
    records = [
        _session("later", profit="3", day=2),
        _session("first", profit="1", day=0),
        _session("middle", profit="2", day=1),
    ]
    report = generate_poker_report(records, "100", recent_sessions=2)
    assert [row.session_id for row in report.sessions] == ["first", "middle", "later"]
    recent_section = report.markdown.split("## Andamento sessioni recenti", 1)[1]
    assert "first" not in recent_section
    assert "middle" in recent_section and "later" in recent_section

def test_single_session_has_no_comparison():
    report = generate_poker_report([_session("only", profit="0")], "100")
    assert report.comparison is None
    assert "Servono almeno due sessioni" in report.markdown

def test_empty_records_produce_explicit_empty_report():
    report = generate_poker_report([], "100")
    assert report.performance.sessions == 0
    assert report.sessions == ()
    assert report.comparison is None
    assert "Nessuna sessione disponibile" in report.markdown

def test_mixed_big_blinds_withhold_aggregate_bb100_but_keep_per_stake_values():
    records = [
        _session("a", profit="10", stakes="NL10", blind="0.10"),
        _session("b", profit="20", stakes="NL20", blind="0.20", day=1),
    ]
    report = generate_poker_report(records, "100")
    assert report.performance.bb_per_100 is None
    assert all(item.bb_per_100 is not None for item in report.performance.by_stakes)

def test_zero_hands_or_duration_render_not_available_without_division_errors():
    record = _session("zero", profit="0", hours=0, hands=0)
    report = generate_poker_report([record], "100")
    assert report.sessions[0].bb_per_100 is None
    assert report.sessions[0].profit_per_hour is None
    assert "| BB/100 |" in report.markdown

def test_optional_coach_report_is_included_and_sample_caveat_is_preserved():
    coach = CoachReport(
        hands_analyzed=50, subjects_analyzed=1, findings_count=0,
        high_priority_count=0, recommendations=(),
        insufficient_sample=("Hero/VPIP-PFR: 50/100 mani minime",),
        summary="Campione insufficiente.",
    )
    report = generate_poker_report(
        [_session("s", profit="2")], "100", coach_report=coach
    )
    assert report.coach_report is coach
    assert "Campione insufficiente" in report.markdown
    assert "Dati insufficienti" in report.markdown

def test_duplicate_ids_are_rejected_by_performance_aggregator():
    records = [_session("dup", profit="1"), _session("dup", profit="2", day=1)]
    with pytest.raises(ValueError, match="unique"):
        generate_poker_report(records, "100")

@pytest.mark.parametrize("value", [True, 1.5, "2", None])
def test_invalid_recent_session_limit_is_rejected(value):
    with pytest.raises(TypeError, match="integer"):
        generate_poker_report([], "100", recent_sessions=value)

def test_non_positive_recent_session_limit_is_rejected():
    with pytest.raises(ValueError, match="positive"):
        generate_poker_report([], "100", recent_sessions=0)

def test_invalid_coach_report_and_records_are_rejected():
    with pytest.raises(TypeError, match="CoachReport"):
        generate_poker_report([], "100", coach_report=object())
    with pytest.raises(TypeError, match="SessionPerformance"):
        generate_poker_report([object()], "100")
    with pytest.raises(TypeError, match="iterable"):
        generate_poker_report(None, "100")

def test_report_is_deterministic_for_same_inputs():
    records = [_session("b", profit="-2", day=1), _session("a", profit="4", day=0)]
    assert generate_poker_report(records, "100") == generate_poker_report(records, "100")
