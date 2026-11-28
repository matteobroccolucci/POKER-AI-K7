from decimal import Decimal

import pytest

from analysis.advanced_hand_analysis import (
    AdvancedHandAnalysis,
    AdvancedPlayerSummary,
    AdvancedPositionSummary,
    Rate,
    StreetActionSummary,
)
from analysis.leak_finder import LeakThresholds, find_leaks


def _player(
    *,
    hands=200,
    vpip=Rate(90, 200),
    pfr=Rate(20, 200),
    three_bet=Rate(1, 40),
    fold_to_three_bet=Rate(32, 40),
    flop_cbet=Rate(10, 40),
    fold_to_flop_cbet=Rate(30, 40),
    afq=0.15,
):
    return AdvancedPlayerSummary(
        player_id="Hero",
        hands=hands,
        vpip_hands=vpip.numerator,
        pfr_hands=pfr.numerator,
        vpip=vpip,
        pfr=pfr,
        three_bet=three_bet,
        four_bet=Rate(0, 0),
        fold_to_three_bet=fold_to_three_bet,
        cold_calls=12,
        flop_cbet=flop_cbet,
        turn_cbet=Rate(0, 0),
        river_cbet=Rate(0, 0),
        fold_to_flop_cbet=fold_to_flop_cbet,
        fold_to_turn_cbet=Rate(0, 0),
        fold_to_river_cbet=Rate(0, 0),
        postflop_aggression_factor=0.2,
        postflop_aggression_frequency=afq,
        net=Decimal("-12.50"),
        streets=(
            StreetActionSummary("preflop", 0, 20, 30, 10, 0),
            StreetActionSummary("flop", 5, 0, 15, 20, 5),
            StreetActionSummary("turn", 0, 0, 0, 0, 0),
            StreetActionSummary("river", 0, 0, 0, 0, 0),
        ),
    )


def _position(
    *,
    hands=200,
    three_bet=Rate(1, 40),
    fold_to_three_bet=Rate(32, 40),
    flop_cbet=Rate(10, 40),
    fold_to_flop_cbet=Rate(30, 40),
):
    return AdvancedPositionSummary(
        position="BTN",
        hands=hands,
        vpip=Rate(100, hands),
        pfr=Rate(40, hands),
        three_bet=three_bet,
        four_bet=Rate(0, 0),
        fold_to_three_bet=fold_to_three_bet,
        cold_calls=3,
        flop_cbet=flop_cbet,
        turn_cbet=Rate(0, 0),
        river_cbet=Rate(0, 0),
        fold_to_flop_cbet=fold_to_flop_cbet,
        fold_to_turn_cbet=Rate(0, 0),
        fold_to_river_cbet=Rate(0, 0),
        postflop_aggression_factor=0.2,
        postflop_aggression_frequency=0.15,
        net=Decimal("-8.00"),
    )


def _analysis(player=None, position=None):
    return AdvancedHandAnalysis(
        hands_analyzed=200,
        players=(player or _player(),),
        positions=(position or _position(),),
    )


def test_detects_multiple_player_signals_with_counts_and_recommendations():
    report = find_leaks(_analysis(), include_positions=False)
    codes = {item.code for item in report.findings}
    assert {
        "PRE_FLOP_LOOSE_PASSIVE",
        "THREE_BET_LOW",
        "FOLD_TO_THREE_BET_HIGH",
        "FLOP_CBET_LOW",
        "FOLD_TO_FLOP_CBET_HIGH",
        "POSTFLOP_AGGRESSION_LOW",
    } <= codes
    finding = next(item for item in report.findings if item.code == "THREE_BET_LOW")
    assert finding.numerator == 1
    assert finding.opportunities == 40
    assert finding.observed == 0.025
    assert finding.recommendation


def test_high_flop_cbet_signal_is_detected():
    player = _player(flop_cbet=Rate(38, 40))
    report = find_leaks(_analysis(player), include_positions=False)
    assert "FLOP_CBET_HIGH" in {item.code for item in report.findings}


def test_position_signals_are_separate_from_player_signals():
    report = find_leaks(_analysis(), include_positions=True)
    position_findings = [item for item in report.findings if item.scope == "position"]
    assert position_findings
    assert all(item.subject == "BTN" for item in position_findings)


def test_low_sample_is_reported_without_creating_a_leak_finding():
    player = _player(
        hands=25,
        vpip=Rate(10, 25),
        pfr=Rate(5, 25),
        three_bet=Rate(0, 3),
        fold_to_three_bet=Rate(3, 3),
    )
    report = find_leaks(
        _analysis(player),
        thresholds=LeakThresholds(min_postflop_opportunities=100),
        include_positions=False,
    )
    assert report.findings == ()
    assert any("25/100" in item for item in report.insufficient_sample)
    assert any("3/30" in item for item in report.insufficient_sample)


def test_zero_opportunity_metrics_are_not_flagged():
    player = _player(
        vpip=Rate(80, 200),
        pfr=Rate(50, 200),
        three_bet=Rate(0, 0),
        fold_to_three_bet=Rate(0, 0),
        flop_cbet=Rate(0, 0),
        fold_to_flop_cbet=Rate(0, 0),
        afq=None,
    )
    player = AdvancedPlayerSummary(
        **{
            **player.__dict__,
            "streets": tuple(
                StreetActionSummary(street, 0, 0, 0, 0, 0)
                for street in ("preflop", "flop", "turn", "river")
            ),
        }
    )
    report = find_leaks(_analysis(player), include_positions=False)
    assert report.findings == ()
    assert len(report.insufficient_sample) >= 4


def test_thresholds_can_be_customized_to_suppress_signals():
    thresholds = LeakThresholds(
        min_hands=1,
        min_preflop_opportunities=1,
        min_postflop_opportunities=1,
        high_vpip=0.90,
        low_pfr=0.01,
        min_vpip_pfr_gap=0.90,
        low_three_bet=0.0,
        high_fold_to_three_bet=1.0,
        low_flop_cbet=0.0,
        high_flop_cbet=1.0,
        high_fold_to_flop_cbet=1.0,
        low_postflop_aggression_frequency=0.0,
    )
    report = find_leaks(_analysis(), thresholds=thresholds, include_positions=False)
    assert report.findings == ()


def test_findings_are_deterministically_sorted_by_severity_then_subject():
    report = find_leaks(_analysis(), include_positions=False)
    keys = [(0 if item.severity == "high" else 1, item.scope, item.subject, item.code)
            for item in report.findings]
    assert keys == sorted(keys)


def test_position_rows_below_minimum_hand_count_are_suppressed():
    position = _position(hands=20)
    report = find_leaks(_analysis(position=position), include_positions=True)
    assert not any(item.scope == "position" for item in report.findings)
    assert any("posizione BTN: 20/100" in item for item in report.insufficient_sample)


def test_invalid_analysis_thresholds_and_flags_are_rejected():
    with pytest.raises(TypeError, match="AdvancedHandAnalysis"):
        find_leaks(object())
    with pytest.raises(TypeError, match="LeakThresholds"):
        find_leaks(_analysis(), thresholds=object())
    with pytest.raises(TypeError, match="include_positions"):
        find_leaks(_analysis(), include_positions=1)
    with pytest.raises(ValueError, match="min_hands"):
        LeakThresholds(min_hands=0)
    with pytest.raises(ValueError, match="between 0 and 1"):
        LeakThresholds(high_vpip=1.1)
    with pytest.raises(ValueError, match="low_pfr"):
        LeakThresholds(high_vpip=0.1, low_pfr=0.2)
