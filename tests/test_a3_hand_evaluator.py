import pytest

from engine.cards import Card
from engine.hand_evaluator import HandCategory, evaluate_five, evaluate_hand, evaluate_hand_score, evaluate_showdown


def cards(*labels):
    return tuple(Card.from_string(label) for label in labels)


@pytest.mark.parametrize(
    "labels,category",
    [
        (("As", "Ks", "Qs", "Js", "Ts"), HandCategory.ROYAL_FLUSH),
        (("9s", "8s", "7s", "6s", "5s"), HandCategory.STRAIGHT_FLUSH),
        (("Ah", "Ad", "Ac", "As", "2h"), HandCategory.FOUR_OF_A_KIND),
        (("Kh", "Kd", "Kc", "2s", "2h"), HandCategory.FULL_HOUSE),
        (("Ah", "Jh", "8h", "4h", "2h"), HandCategory.FLUSH),
        (("9h", "8d", "7c", "6s", "5h"), HandCategory.STRAIGHT),
        (("Qh", "Qd", "Qc", "As", "2h"), HandCategory.THREE_OF_A_KIND),
        (("Jh", "Jd", "4c", "4s", "2h"), HandCategory.TWO_PAIR),
        (("Ah", "Ad", "Kc", "Qs", "2h"), HandCategory.ONE_PAIR),
        (("Ah", "Jd", "8c", "5s", "2h"), HandCategory.HIGH_CARD),
    ],
)
def test_all_hand_categories(labels, category):
    assert evaluate_five(cards(*labels)).category == category


def test_category_order_matches_poker_strength():
    assert list(HandCategory) == sorted(HandCategory)


def test_wheel_straight():
    hand = evaluate_five(cards("As", "2d", "3c", "4h", "5s"))
    assert hand.category == HandCategory.STRAIGHT
    assert hand.tiebreak == (5,)


def test_six_high_straight_beats_wheel():
    wheel = evaluate_five(cards("As", "2d", "3c", "4h", "5s"))
    six_high = evaluate_five(cards("2s", "3d", "4c", "5h", "6s"))
    assert six_high > wheel


def test_straight_flush_beats_four_of_a_kind():
    straight_flush = evaluate_five(cards("9s", "8s", "7s", "6s", "5s"))
    quads = evaluate_five(cards("Ah", "Ad", "Ac", "As", "2h"))
    assert straight_flush > quads


def test_royal_flush_is_top_category():
    royal = evaluate_five(cards("As", "Ks", "Qs", "Js", "Ts"))
    lower_straight_flush = evaluate_five(cards("Ks", "Qs", "Js", "Ts", "9s"))
    assert royal > lower_straight_flush
    assert royal.tiebreak == ()


def test_flush_uses_all_five_kickers():
    ace_high = evaluate_five(cards("Ah", "Jh", "8h", "4h", "2h"))
    king_high = evaluate_five(cards("Kh", "Qh", "Jh", "8h", "4h"))
    assert ace_high > king_high


def test_pair_tiebreak_uses_all_kickers_in_order():
    stronger = evaluate_five(cards("As", "Ad", "Kc", "Qh", "2s"))
    weaker = evaluate_five(cards("Ah", "Ac", "Kd", "Jh", "Ts"))
    assert stronger > weaker


def test_two_pair_compares_second_pair_before_kicker():
    stronger = evaluate_five(cards("As", "Ad", "Kc", "Kh", "2s"))
    weaker = evaluate_five(cards("Ah", "Ac", "Qd", "Qh", "3s"))
    assert stronger > weaker


def test_full_house_compares_trips_then_pair():
    stronger = evaluate_five(cards("Ah", "Ad", "Ac", "Ks", "Kh"))
    weaker = evaluate_five(cards("As", "Ac", "Kc", "Kd", "Kh"))
    assert stronger > weaker


def test_quads_use_kicker_to_break_tie():
    stronger = evaluate_five(cards("Ah", "Ad", "Ac", "As", "Kh"))
    weaker = evaluate_five(cards("As", "Ac", "Ad", "Ah", "Qh"))
    assert stronger > weaker


def test_seven_card_best_five_two_pair():
    result = evaluate_hand(cards("As", "Ad", "Kc", "Kh", "Qs", "2d", "3c"))
    assert result.category == HandCategory.TWO_PAIR
    assert result.tiebreak == (14, 13, 12)
    assert len(result.best_five) == 5


def test_seven_card_two_trips_make_full_house():
    result = evaluate_hand(cards("As", "Ad", "Ac", "Ks", "Kd", "Kc", "2h"))
    assert result.category == HandCategory.FULL_HOUSE
    assert result.tiebreak == (14, 13)


def test_seven_card_three_pairs_choose_top_two_and_best_kicker():
    result = evaluate_hand(cards("As", "Ad", "Ks", "Kd", "Qs", "Qd", "Jh"))
    assert result.category == HandCategory.TWO_PAIR
    assert result.tiebreak == (14, 13, 12)


def test_seven_card_best_five_can_be_flush():
    result = evaluate_hand(cards("Ah", "Jh", "8h", "4h", "2h", "Ks", "Kd"))
    assert result.category == HandCategory.FLUSH
    assert result.tiebreak == (14, 11, 8, 4, 2)


def test_hand_rank_equality_ignores_suits_and_selected_cards():
    first = evaluate_five(cards("As", "Ad", "Kc", "Qh", "2s"))
    second = evaluate_five(cards("Ah", "Ac", "Kd", "Qs", "2d"))
    assert first == second
    assert hash(first) == hash(second)


def test_hand_rank_compares_by_poker_strength():
    pair = evaluate_five(cards("As", "Ad", "Kc", "Qh", "2s"))
    high = evaluate_five(cards("Ks", "Qd", "Jc", "9h", "2d"))
    assert pair > high


def test_evaluate_five_requires_exactly_five_cards():
    with pytest.raises(ValueError, match="exactly five"):
        evaluate_five(cards("As", "Kd", "Qc", "Jh"))


@pytest.mark.parametrize("labels", [
    ("As", "Kd", "Qc", "Jh"),
    ("As", "Kd", "Qc", "Jh", "Ts", "9d", "8c", "7h"),
    ("As", "Kd", "Qc", "Jh", "Ts", "As"),
])
def test_evaluate_hand_rejects_invalid_card_count_or_duplicates(labels):
    with pytest.raises(ValueError):
        evaluate_hand(cards(*labels))


def test_showdown_split_winners():
    players = {
        "p1": cards("As", "Kd"),
        "p2": cards("Ah", "Kc"),
    }
    winners = evaluate_showdown(players, cards("2s", "3d", "4c", "5h", "6s"))
    assert set(winners) == {"p1", "p2"}


def test_showdown_uses_best_hand_not_hole_card_rank():
    players = {
        "p1": cards("As", "Ad"),
        "p2": cards("Kh", "Kc"),
    }
    board = cards("2s", "7d", "9c", "Jh", "Qs")
    assert evaluate_showdown(players, board) == ["p1"]


def test_showdown_rejects_duplicate_between_players():
    with pytest.raises(ValueError, match="duplicate"):
        evaluate_showdown(
            {"p1": cards("As", "Kd"), "p2": cards("As", "Qd")},
            cards("2s", "3d", "4c", "5h", "6s"),
        )


def test_showdown_rejects_duplicate_between_hole_and_board():
    with pytest.raises(ValueError, match="duplicate"):
        evaluate_showdown(
            {"p1": cards("As", "Kd"), "p2": cards("Ah", "Kc")},
            cards("As", "3d", "4c", "5h", "6s"),
        )


def test_showdown_requires_five_card_board():
    with pytest.raises(ValueError, match="five-card board"):
        evaluate_showdown(
            {"p1": cards("As", "Kd"), "p2": cards("Ah", "Kc")},
            cards("2s", "3d", "4c"),
        )


def test_showdown_requires_at_least_two_players():
    with pytest.raises(ValueError, match="at least two"):
        evaluate_showdown(
            {"p1": cards("As", "Kd")},
            cards("2s", "3d", "4c", "5h", "6s"),
        )


def test_showdown_rejects_wrong_hole_card_count():
    with pytest.raises(ValueError, match="exactly two"):
        evaluate_showdown(
            {"p1": cards("As"), "p2": cards("Ah", "Kc")},
            cards("2s", "3d", "4c", "5h", "6s"),
        )



def test_fast_score_matches_reference_evaluator_on_random_five_to_seven_card_hands():
    import random

    rng = random.Random(20261129)
    deck = [Card(rank, suit) for suit in ("h", "d", "c", "s") for rank in range(2, 15)]
    for count in (5, 6, 7):
        for _ in range(500):
            hand = tuple(rng.sample(deck, count))
            assert evaluate_hand_score(hand) == evaluate_hand(hand).score


@pytest.mark.parametrize("labels", [
    ("As", "Ks", "Qs", "Js", "Ts"),
    ("As", "2s", "3s", "4s", "5s", "Kd", "Qc"),
    ("As", "Ad", "Ac", "Ks", "Kd", "Kc", "2h"),
    ("As", "Ad", "Ks", "Kd", "Qs", "Qd", "Jh"),
    ("Ah", "Jh", "8h", "4h", "2h", "Ks", "Kd"),
])
def test_fast_score_matches_reference_on_special_seven_card_patterns(labels):
    hand = cards(*labels)
    assert evaluate_hand_score(hand) == evaluate_hand(hand).score


def test_fast_score_rejects_invalid_card_count():
    with pytest.raises(ValueError, match="5, 6 or 7"):
        evaluate_hand_score(cards("As", "Kd", "Qc", "Jh"))
