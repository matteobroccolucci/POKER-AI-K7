from dataclasses import replace
from decimal import Decimal
import pytest
from analysis.advanced_hand_analysis import (
    AdvancedHandAnalysis, AdvancedPlayerSummary, AdvancedPositionSummary,
    Rate, StreetActionSummary,
)
from analysis.leak_finder import LeakThresholds, find_leaks
from analysis.poker_coach import build_coaching_report

def _analysis(*, hands=200):
    low_sample = hands < 100
    player = AdvancedPlayerSummary(
        player_id="Hero", hands=hands, vpip_hands=90, pfr_hands=20,
        vpip=Rate(90, hands), pfr=Rate(20, hands), three_bet=Rate(0, 3) if low_sample else Rate(1, 40),
        four_bet=Rate(0, 0), fold_to_three_bet=Rate(0, 3) if low_sample else Rate(32, 40),
        cold_calls=1 if low_sample else 10,
        flop_cbet=Rate(0, 3) if low_sample else Rate(10, 40),
        turn_cbet=Rate(0, 0), river_cbet=Rate(0, 0),
        fold_to_flop_cbet=Rate(0, 3) if low_sample else Rate(30, 40), fold_to_turn_cbet=Rate(0, 0),
        fold_to_river_cbet=Rate(0, 0), postflop_aggression_factor=0.2,
        postflop_aggression_frequency=0.15, net=Decimal("-5"),
        streets=(
            StreetActionSummary("preflop", 0, 2 if low_sample else 20, 3 if low_sample else 30, 1 if low_sample else 10, 0),
            StreetActionSummary("flop", 0 if low_sample else 5, 0, 0 if low_sample else 15, 0 if low_sample else 20, 0),
            StreetActionSummary("turn", 0, 0, 0, 0, 0),
            StreetActionSummary("river", 0, 0, 0, 0, 0),
        ),
    )
    return AdvancedHandAnalysis(hands, (player,), ())

def test_builds_prioritized_study_recommendations_from_g3():
    analysis = _analysis()
    leaks = find_leaks(analysis, include_positions=False)
    report = build_coaching_report(analysis, leaks)
    assert report.hands_analyzed == 200
    assert report.findings_count == len(leaks.findings)
    assert report.recommendations
    assert report.recommendations[0].priority == "high"
    assert all(item.study_focus and item.exercise and item.progress_check
               for item in report.recommendations)
    assert "aree di revisione" in report.summary

def test_recommendations_are_bounded_and_zero_is_allowed():
    analysis = _analysis()
    leaks = find_leaks(analysis, include_positions=False)
    assert len(build_coaching_report(analysis, leaks, max_recommendations=2).recommendations) == 2
    assert build_coaching_report(analysis, leaks, max_recommendations=0).recommendations == ()

def test_low_sample_is_carried_forward_without_inventing_findings():
    analysis = _analysis(hands=10)
    leaks = find_leaks(analysis, thresholds=LeakThresholds(), include_positions=False)
    report = build_coaching_report(analysis, leaks)
    assert report.findings_count == 0
    assert report.recommendations == ()
    assert report.insufficient_sample
    assert "campione è ancora limitato" in report.summary

def test_no_findings_with_sufficient_sample_is_not_claimed_as_proof():
    analysis = _analysis()
    thresholds = LeakThresholds(
        min_hands=1, min_preflop_opportunities=1, min_postflop_opportunities=1,
        high_vpip=1.0, low_pfr=0.0, min_vpip_pfr_gap=1.0,
        low_three_bet=0.0, high_fold_to_three_bet=1.0,
        low_flop_cbet=0.0, high_flop_cbet=1.0,
        high_fold_to_flop_cbet=1.0, low_postflop_aggression_frequency=0.0,
    )
    report = build_coaching_report(
        analysis, find_leaks(analysis, thresholds=thresholds, include_positions=False)
    )
    assert "Non equivale" in report.summary

def test_empty_analysis_has_clear_summary():
    analysis = AdvancedHandAnalysis(0, (), ())
    report = build_coaching_report(analysis, find_leaks(analysis))
    assert report.hands_analyzed == 0
    assert report.recommendations == ()
    assert "Nessuna mano analizzata" in report.summary

def test_position_findings_are_preserved_as_position_coaching():
    analysis = _analysis()
    p = analysis.players[0]
    position = AdvancedPositionSummary(
        position="BTN", hands=200, vpip=p.vpip, pfr=p.pfr, three_bet=p.three_bet,
        four_bet=p.four_bet, fold_to_three_bet=p.fold_to_three_bet,
        cold_calls=p.cold_calls, flop_cbet=p.flop_cbet, turn_cbet=p.turn_cbet,
        river_cbet=p.river_cbet, fold_to_flop_cbet=p.fold_to_flop_cbet,
        fold_to_turn_cbet=p.fold_to_turn_cbet, fold_to_river_cbet=p.fold_to_river_cbet,
        postflop_aggression_factor=p.postflop_aggression_factor,
        postflop_aggression_frequency=p.postflop_aggression_frequency, net=p.net,
    )
    analysis = replace(analysis, positions=(position,))
    report = build_coaching_report(analysis, find_leaks(analysis))
    assert any(item.scope == "position" and item.subject == "BTN"
               for item in report.recommendations)

def test_stale_or_mismatched_leak_report_is_rejected():
    analysis = _analysis()
    leaks = find_leaks(analysis, include_positions=False)
    bad_report = replace(leaks, findings=(replace(leaks.findings[0], subject="Missing"),))
    with pytest.raises(ValueError, match="absent from the analysis"):
        build_coaching_report(analysis, bad_report)

@pytest.mark.parametrize("analysis,leaks", [(object(), object()), (_analysis(), object())])
def test_invalid_input_objects_are_rejected(analysis, leaks):
    with pytest.raises(TypeError):
        build_coaching_report(analysis, leaks)

@pytest.mark.parametrize("value", [True, 1.5, "2", None])
def test_invalid_recommendation_limits_are_rejected(value):
    analysis = _analysis()
    leaks = find_leaks(analysis, include_positions=False)
    with pytest.raises(TypeError, match="integer"):
        build_coaching_report(analysis, leaks, max_recommendations=value)

def test_negative_recommendation_limit_is_rejected():
    analysis = _analysis()
    leaks = find_leaks(analysis, include_positions=False)
    with pytest.raises(ValueError, match="cannot be negative"):
        build_coaching_report(analysis, leaks, max_recommendations=-1)

def test_report_is_immutable_and_deterministic():
    analysis = _analysis()
    leaks = find_leaks(analysis, include_positions=False)
    first = build_coaching_report(analysis, leaks)
    assert first == build_coaching_report(analysis, leaks)
    with pytest.raises(AttributeError):
        first.summary = "changed"


def test_high_priority_count_includes_findings_beyond_recommendation_limit():
    analysis = _analysis()
    leaks = find_leaks(analysis, include_positions=False)
    report = build_coaching_report(analysis, leaks, max_recommendations=1)
    assert len(report.recommendations) == 1
    assert report.high_priority_count == sum(
        item.severity == "high" for item in leaks.findings
    )
