from decimal import Decimal

import pytest

from analysis.advanced_hand_analysis import analyze_hand_histories
from analysis.hand_history import import_pokerstars_text


HAND = """PokerStars Hand #9001: Hold'em No Limit ($0.01/$0.02 USD) - 2026/11/28 20:00:00
Table 'G2Test' 6-max Seat #1 is the button
Seat 1: Alice ($2.00 in chips)
Seat 2: Bob ($2.00 in chips)
Seat 3: Carol ($2.00 in chips)
Seat 4: Dave ($2.00 in chips)
Seat 5: Erin ($2.00 in chips)
Seat 6: Frank ($2.00 in chips)
Bob: posts small blind $0.01
Carol: posts big blind $0.02
*** HOLE CARDS ***
Dealt to Dave [As Kd]
Dave: raises $0.04 to $0.06
Erin: calls $0.06
Frank: raises $0.18 to $0.24
Alice: folds
Bob: folds
Carol: folds
Dave: calls $0.18
Erin: folds
*** FLOP *** [2c 3d 4h]
Dave: checks
Frank: bets $0.30
Dave: calls $0.30
*** TURN *** [2c 3d 4h] [5s]
Dave: checks
Frank: checks
*** RIVER *** [2c 3d 4h 5s] [9c]
Dave: bets $0.60
Frank: folds
*** SUMMARY ***
Total pot $1.20 | Rake $0.00
"""


def _hand():
    return import_pokerstars_text(HAND).hands[0]


def test_preflop_three_bet_four_bet_and_fold_to_three_bet_denominators():
    result = analyze_hand_histories((_hand(),))
    players = {item.player_id: item for item in result.players}

    frank = players["Frank"]
    assert frank.three_bet == type(frank.three_bet)(1, 1)
    assert frank.three_bet.value == 1.0
    assert frank.four_bet == type(frank.four_bet)(0, 0)
    assert frank.fold_to_three_bet.opportunities == 0

    dave = players["Dave"]
    assert dave.vpip.value == 1.0
    assert dave.pfr.value == 1.0
    assert dave.fold_to_three_bet.opportunities == 1
    assert dave.fold_to_three_bet.numerator == 0

    erin = players["Erin"]
    assert erin.cold_calls == 1
    assert erin.fold_to_three_bet.value == 1.0
    assert erin.four_bet.opportunities == 1


def test_three_bet_opportunities_are_attributed_to_each_player_who_faced_open():
    result = analyze_hand_histories((_hand(),))
    players = {item.player_id: item for item in result.players}
    assert players["Erin"].three_bet.opportunities == 1
    assert players["Frank"].three_bet.opportunities == 1
    assert players["Alice"].three_bet.opportunities == 0


def test_flop_and_turn_continuation_bets_use_action_opportunities():
    result = analyze_hand_histories((_hand(),))
    frank = {item.player_id: item for item in result.players}["Frank"]
    assert frank.flop_cbet.opportunities == 1
    assert frank.flop_cbet.numerator == 1
    assert frank.turn_cbet.opportunities == 1
    assert frank.turn_cbet.numerator == 0
    assert frank.river_cbet.opportunities == 0
    assert frank.river_cbet.value is None


def test_postflop_aggression_factor_and_frequency_are_not_infinite():
    result = analyze_hand_histories((_hand(),))
    players = {item.player_id: item for item in result.players}
    dave = players["Dave"]
    assert dave.postflop_aggression_factor == 1.0
    assert dave.postflop_aggression_frequency == 0.5
    assert dave.fold_to_flop_cbet == type(dave.fold_to_flop_cbet)(0, 1)
    frank = players["Frank"]
    assert frank.postflop_aggression_factor is None
    assert frank.postflop_aggression_frequency == 0.5


def test_street_action_counts_are_available_and_separated():
    result = analyze_hand_histories((_hand(),))
    dave = {item.player_id: item for item in result.players}["Dave"]
    streets = {item.street: item for item in dave.streets}
    assert streets["flop"].checks == 1
    assert streets["flop"].calls == 1
    assert streets["turn"].checks == 1
    assert streets["river"].bets == 1


def test_position_summaries_aggregate_player_observations_by_seat_position():
    result = analyze_hand_histories((_hand(),))
    positions = {item.position: item for item in result.positions}
    assert positions["UTG"].hands == 1
    assert positions["UTG"].vpip.value == 1.0
    assert positions["UTG"].pfr.value == 1.0
    assert positions["MP"].cold_calls == 1
    assert positions["UTG"].fold_to_flop_cbet == type(
        positions["UTG"].fold_to_flop_cbet
    )(0, 1)


def test_player_filter_limits_player_and_position_rows():
    result = analyze_hand_histories((_hand(),), player_id="Dave")
    assert [item.player_id for item in result.players] == ["Dave"]
    assert [item.position for item in result.positions] == ["UTG"]


def test_empty_input_returns_empty_analysis():
    result = analyze_hand_histories(())
    assert result.hands_analyzed == 0
    assert result.players == ()
    assert result.positions == ()


def test_invalid_hand_collection_and_player_filter_are_rejected():
    with pytest.raises(TypeError, match="ImportedHand"):
        analyze_hand_histories((object(),))
    with pytest.raises(ValueError, match="player_id"):
        analyze_hand_histories((_hand(),), player_id="")


def test_zero_opportunity_rates_are_none_not_zero_or_nan():
    result = analyze_hand_histories((_hand(),), player_id="Alice")
    alice = result.players[0]
    assert alice.three_bet.value is None
    assert alice.flop_cbet.value is None
    assert alice.postflop_aggression_factor is None


def test_net_results_are_carried_forward_without_float_conversion():
    result = analyze_hand_histories((_hand(),))
    players = {item.player_id: item for item in result.players}
    assert isinstance(players["Dave"].net, Decimal)


def test_four_bet_is_counted_against_recorded_four_bet_opportunity():
    text = """PokerStars Hand #9002: Hold'em No Limit ($0.01/$0.02 USD) - 2026/11/28 20:05:00
Table 'FourBet' 6-max Seat #1 is the button
Seat 1: Alice ($2.00 in chips)
Seat 2: Bob ($2.00 in chips)
Seat 3: Carol ($2.00 in chips)
Seat 4: Dave ($2.00 in chips)
Seat 5: Erin ($2.00 in chips)
Seat 6: Frank ($2.00 in chips)
Bob: posts small blind $0.01
Carol: posts big blind $0.02
*** HOLE CARDS ***
Dealt to Dave [As Kd]
Dave: raises $0.04 to $0.06
Erin: folds
Frank: raises $0.18 to $0.24
Alice: folds
Bob: folds
Carol: folds
Dave: raises $0.36 to $0.60
Frank: folds
*** SUMMARY ***
Total pot $0.90 | Rake $0.00
"""
    result = analyze_hand_histories(import_pokerstars_text(text).hands)
    dave = {item.player_id: item for item in result.players}["Dave"]
    assert dave.four_bet == type(dave.four_bet)(1, 1)
    assert dave.fold_to_three_bet == type(dave.fold_to_three_bet)(0, 1)


def test_checking_flop_is_a_missed_cbet_opportunity():
    text = HAND.replace(
        "Frank: bets $0.30\nDave: calls $0.30",
        "Frank: checks\nDave: checks",
    )
    frank = {
        item.player_id: item
        for item in analyze_hand_histories(import_pokerstars_text(text).hands).players
    }["Frank"]
    assert frank.flop_cbet.opportunities == 1
    assert frank.flop_cbet.numerator == 0
    assert frank.turn_cbet.opportunities == 0


def test_side_pot_collection_is_included_in_realized_net():
    text = HAND.replace(
        "*** SUMMARY ***",
        "Frank collected $1.20 from side pot\n*** SUMMARY ***",
    )
    hand = import_pokerstars_text(text).hands[0]
    assert hand.collected == (("Frank", Decimal("1.20")),)


def test_fold_to_flop_cbet_counts_only_players_who_actually_face_the_bet():
    text = HAND.replace("Dave: calls $0.30", "Dave: folds")
    dave = {
        item.player_id: item
        for item in analyze_hand_histories(import_pokerstars_text(text).hands).players
    }["Dave"]
    assert dave.fold_to_flop_cbet.opportunities == 1
    assert dave.fold_to_flop_cbet.numerator == 1
    assert dave.fold_to_flop_cbet.value == 1.0


def test_no_fold_to_cbet_opportunity_when_preflop_aggressor_does_not_bet():
    text = HAND.replace(
        "Frank: bets $0.30\nDave: calls $0.30",
        "Frank: checks\nDave: checks",
    )
    dave = {
        item.player_id: item
        for item in analyze_hand_histories(import_pokerstars_text(text).hands).players
    }["Dave"]
    assert dave.fold_to_flop_cbet.opportunities == 0
    assert dave.fold_to_flop_cbet.value is None
