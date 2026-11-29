from datetime import datetime, timezone
from decimal import Decimal
import re

import pytest

from analysis.poker_report import generate_poker_report
from analysis.performance import SessionPerformance
from analysis.dashboard import build_dashboard_html


def _session(session_id="s1", profit="12.5", stakes="NL10", day=1, hands=100):
    return SessionPerformance(
        session_id=session_id,
        stakes=stakes,
        hands_played=hands,
        big_blind=Decimal("0.10"),
        profit_loss=Decimal(profit),
        total_buy_ins=Decimal("20"),
        duration_seconds=3600,
        ended_at=datetime(2026, 11, day, 20, tzinfo=timezone.utc),
    )


def _html(records):
    report = generate_poker_report(records, Decimal("100"))
    return build_dashboard_html(report)


def test_dashboard_contains_key_metrics_and_tables():
    html = _html([_session("a", "10", day=1), _session("b", "-3", day=2)])
    assert "<!doctype html>" in html
    assert "Profit/Loss" in html
    assert "Bankroll finale" in html
    assert "Andamento bankroll" in html
    assert "Profit/Loss per sessione" in html
    assert "Performance per limite" in html
    assert "Sessioni" in html
    assert "NL10" in html
    assert "a" in html and "b" in html


def test_dashboard_is_self_contained_and_has_no_scripts_or_remote_assets():
    html = _html([_session()])
    assert "<script" not in html.lower()
    assert "https://" not in html
    assert "<link" not in html.lower()
    assert "<style>" in html
    assert "<svg" in html


def test_dashboard_escapes_untrusted_session_and_stakes_text():
    html = _html([_session("<img src=x onerror=alert(1)>", "1", "<script>alert(1)</script>")])
    assert "<img src=x" not in html
    assert "<script>alert(1)</script>" not in html
    assert "&lt;img" in html
    assert "&lt;script&gt;" in html


def test_dashboard_handles_empty_report():
    html = _html([])
    assert "Dati non disponibili." in html
    assert "Nessuna sessione disponibile." in html
    assert "Nessun dato per limite." in html
    assert "Bankroll finale" in html


def test_dashboard_handles_single_point_and_constant_bankroll():
    html = _html([_session()])
    assert html.count("<circle ") == 1
    assert "Andamento bankroll" in html


def test_dashboard_handles_all_negative_and_zero_session_results():
    html = _html([_session("loss", "-20", day=1), _session("zero", "0", day=2)])
    assert "<rect " in html
    assert "Profit/Loss per sessione" in html


def test_dashboard_escapes_generated_svg_labels():
    html = _html([_session("<b>session</b>", "1", day=1)])
    assert "&lt;b&gt;session&lt;/b&gt;" in html
    assert "<b>session</b>" not in html


def test_dashboard_rejects_wrong_report_type():
    with pytest.raises(TypeError, match="PokerReport"):
        build_dashboard_html(object())


def test_dashboard_includes_coaching_without_raw_html_interpretation():
    from analysis.poker_coach import CoachReport, StudyRecommendation
    session = _session()
    coach = CoachReport(
        hands_analyzed=100,
        subjects_analyzed=1,
        findings_count=1,
        high_priority_count=1,
        recommendations=(StudyRecommendation(
            code="THREE_BET_LOW",
            subject="<player>",
            scope="player",
            priority="high",
            title="Review <range>",
            evidence="3/30",
            study_focus="Range <focus>",
            exercise="Study & compare",
            progress_check="Recheck <stats>",
        ),),
        insufficient_sample=("<small sample>",),
        summary="Coach <summary>",
    )
    report = generate_poker_report([session], 100, coach_report=coach)
    html = build_dashboard_html(report)
    assert "&lt;summary&gt;" in html
    assert "Review &lt;range&gt;" in html
    assert "Study &amp; compare" in html
    assert "<small sample>" not in html


def test_dashboard_contains_no_live_play_or_automation_features():
    html = _html([_session()])
    assert "Nessun accesso a tavoli live" in html
    assert "automazione di puntate" in html
