from decimal import Decimal

import pytest

from analysis.hand_history import (
    HandHistoryParseError,
    import_pokerstars_text,
    summarize_hand_histories,
)


HAND_1 = """PokerStars Hand #123456: Hold'em No Limit ($0.01/$0.02 USD) - 2026/11/28 20:00:00
Table 'Example' 6-max Seat #1 is the button
Seat 1: Alice ($1.00 in chips)
Seat 2: Bob ($1.00 in chips)
Alice: posts small blind $0.01
Bob: posts big blind $0.02
*** HOLE CARDS ***
Dealt to Alice [As Kd]
Bob: folds
Alice collected $0.03 from pot
*** SUMMARY ***
Total pot $0.03 | Rake $0.00
"""

HAND_2 = """PokerStars Hand #123457: Hold'em No Limit ($0.01/$0.02 USD) - 2026/11/28 20:01:00
Table 'Example' 6-max Seat #2 is the button
Seat 1: Alice ($1.00 in chips)
Seat 2: Bob ($1.00 in chips)
Bob: posts small blind $0.01
Alice: posts big blind $0.02
*** HOLE CARDS ***
Dealt to Bob [Qc Qs]
Alice: calls $0.01
Bob: raises $0.04 to $0.05
Alice: folds
Bob collected $0.08 from pot
*** SUMMARY ***
Total pot $0.08 | Rake $0.00
"""


def test_imports_basic_cash_hands_and_metadata():
    result = import_pokerstars_text(HAND_1 + "\n" + HAND_2)
    assert len(result.hands) == 2
    assert result.issues == ()
    first = result.hands[0]
    assert first.hand_id == "123456"
    assert first.small_blind == Decimal("0.01")
    assert first.big_blind == Decimal("0.02")
    assert first.currency == "USD"
    assert first.table_name == "Example"
    assert first.button_seat == 1
    assert first.hero == "Alice"
    assert tuple(map(str, first.hero_hole)) == ("As", "Kd")
    assert first.played_at.year == 2026


def test_parses_posts_calls_raises_folds_and_collects_incrementally():
    hand = import_pokerstars_text(HAND_2).hands[0]
    actions = [(item.player_id, item.action, item.amount, item.raise_to) for item in hand.actions]
    assert ("Bob", "small_blind", Decimal("0.01"), None) in actions
    assert ("Alice", "big_blind", Decimal("0.02"), None) in actions
    assert ("Alice", "call", Decimal("0.01"), None) in actions
    assert ("Bob", "raise", Decimal("0.04"), Decimal("0.05")) in actions
    assert ("Alice", "fold", Decimal("0"), None) in actions
    assert hand.collected == (("Bob", Decimal("0.08")),)
    assert hand.total_pot == Decimal("0.08")
    assert hand.rake == Decimal("0.00")


def test_calculates_net_results_from_contributions_and_collected_amounts():
    hand = import_pokerstars_text(HAND_2).hands[0]
    assert hand.contributions == {
        "Bob": Decimal("0.05"),
        "Alice": Decimal("0.03"),
    }
    assert hand.net_results == {
        "Alice": Decimal("-0.03"),
        "Bob": Decimal("0.03"),
    }


def test_assigns_heads_up_positions_relative_to_button():
    first, second = import_pokerstars_text(HAND_1 + "\n" + HAND_2).hands
    assert first.position_of("Alice") == "BTN/SB"
    assert first.position_of("Bob") == "BB"
    assert second.position_of("Bob") == "BTN/SB"
    assert second.position_of("Alice") == "BB"


def test_summarizes_player_and_position_vpip_pfr_and_net():
    hands = import_pokerstars_text(HAND_1 + "\n" + HAND_2).hands
    summary = summarize_hand_histories(hands)
    players = {item.player_id: item for item in summary.players}
    assert summary.hands_imported == 2
    assert players["Alice"].hands == 2
    assert players["Alice"].vpip_hands == 1
    assert players["Alice"].pfr_hands == 0
    assert players["Bob"].vpip_hands == 1
    assert players["Bob"].pfr_hands == 1
    assert players["Alice"].net == Decimal("-0.01")
    assert players["Bob"].net == Decimal("0.01")
    positions = {item.position: item for item in summary.positions}
    assert positions["BTN/SB"].hands == 2
    assert positions["BB"].hands == 2


def test_parses_flop_turn_river_and_rejects_duplicate_board_cards():
    text = """PokerStars Hand #200: Hold'em No Limit ($0.50/$1.00 USD) - 2026/11/28 21:00:00
Table 'Board' 6-max Seat #1 is the button
Seat 1: Hero ($100 in chips)
Seat 2: Villain ($100 in chips)
Dealt to Hero [As Kd]
*** FLOP *** [2c 3d 4h]
*** TURN *** [2c 3d 4h] [5s]
*** RIVER *** [2c 3d 4h 5s] [9c]
*** SUMMARY ***
Total pot $0.00 | Rake $0.00
"""
    hand = import_pokerstars_text(text).hands[0]
    assert tuple(map(str, hand.board)) == ("2c", "3d", "4h", "5s", "9c")
    bad = text.replace("[9c]", "[As]")
    with pytest.raises(HandHistoryParseError, match="overlap"):
        import_pokerstars_text(bad)


def test_strict_false_reports_bad_blocks_and_keeps_valid_hands():
    text = HAND_1 + "\nPokerStars Hand #bad: Omaha Hi-Lo\nnot a supported game\n" + HAND_2
    result = import_pokerstars_text(text, strict=False)
    assert [hand.hand_id for hand in result.hands] == ["123456", "123457"]
    assert len(result.issues) == 1
    assert "only Hold'em" in result.issues[0].message


def test_strict_mode_identifies_the_invalid_source_block():
    text = HAND_1 + "\nPokerStars Hand #bad: Omaha Hi-Lo\n"
    with pytest.raises(HandHistoryParseError, match="block 2"):
        import_pokerstars_text(text)


def test_rejects_non_text_and_missing_headers():
    with pytest.raises(TypeError):
        import_pokerstars_text(b"not text")
    with pytest.raises(HandHistoryParseError, match="no PokerStars"):
        import_pokerstars_text("empty file")


def test_rejects_invalid_seat_and_hero_consistency():
    duplicate_seats = HAND_1.replace(
        "Seat 2: Bob", "Seat 1: Bob"
    )
    with pytest.raises(HandHistoryParseError, match="duplicate seat"):
        import_pokerstars_text(duplicate_seats)
    missing_hero = HAND_1.replace("Seat 1: Alice", "Seat 1: Carol")
    with pytest.raises(HandHistoryParseError, match="hero is not present"):
        import_pokerstars_text(missing_hero)


def test_uncalled_bet_return_reduces_player_contribution():
    text = """PokerStars Hand #300: Hold'em No Limit ($0.01/$0.02 USD) - 2026/11/28 22:00:00
Table 'Returns' 6-max Seat #1 is the button
Seat 1: Alice ($1.00 in chips)
Seat 2: Bob ($1.00 in chips)
Alice: posts small blind $0.01
Bob: posts big blind $0.02
*** HOLE CARDS ***
Dealt to Alice [As Kd]
Alice: raises $0.04 to $0.05
Bob: folds
Uncalled bet ($0.02) returned to Alice
Alice collected $0.05 from pot
*** SUMMARY ***
Total pot $0.05 | Rake $0.00
"""
    hand = import_pokerstars_text(text).hands[0]
    assert hand.contributions["Alice"] == Decimal("0.03")
    assert hand.net_results["Alice"] == Decimal("0.02")


def test_multiple_collected_pots_are_aggregated_for_player_net():
    text = HAND_1.replace(
        "Alice collected $0.03 from pot",
        "Alice collected $0.02 from pot\nAlice collected $0.01 from pot",
    )
    hand = import_pokerstars_text(text).hands[0]
    assert hand.net_results["Alice"] == Decimal("0.02")


def test_six_max_position_mapping_covers_all_positions():
    text = """PokerStars Hand #400: Hold'em No Limit ($0.01/$0.02 USD) - 2026/11/28 22:10:00
Table 'SixMax' 6-max Seat #3 is the button
Seat 1: A ($1.00 in chips)
Seat 2: B ($1.00 in chips)
Seat 3: C ($1.00 in chips)
Seat 4: D ($1.00 in chips)
Seat 5: E ($1.00 in chips)
Seat 6: F ($1.00 in chips)
*** SUMMARY ***
Total pot $0.00 | Rake $0.00
"""
    hand = import_pokerstars_text(text).hands[0]
    assert [hand.position_of(name) for name in ("C", "D", "E", "F", "A", "B")] == [
        "BTN", "SB", "BB", "UTG", "MP", "CO"
    ]


def test_rejects_fixed_limit_holdem_as_unsupported_betting_structure():
    fixed_limit = HAND_1.replace("Hold'em No Limit", "Hold'em Limit")
    with pytest.raises(HandHistoryParseError, match="only No-Limit"):
        import_pokerstars_text(fixed_limit)
