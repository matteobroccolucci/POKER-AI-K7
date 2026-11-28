import pytest

from engine.cards import Card
from engine.hand_evaluator import HandCategory, evaluate_five, evaluate_hand, evaluate_showdown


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


def test_wheel_straight():
    hand = evaluate_five(cards("As", "2d", "3c", "4h", "5s"))
    assert hand.category == HandCategory.STRAIGHT
    assert hand.tiebreak == (5,)


def test_seven_card_best_five():
    result = evaluate_hand(cards("As", "Ad", "Kc", "Kh", "Qs", "2d", "3c"))
    assert result.category == HandCategory.TWO_PAIR
    assert result.tiebreak == (14, 13, 12)


def test_hand_rank_compares_by_poker_strength():
    pair = evaluate_five(cards("As", "Ad", "Kc", "Qh", "2s"))
    high = evaluate_five(cards("Ks", "Qd", "Jc", "9h", "2d"))
    assert pair > high


def test_showdown_split_winners():
    players = {
        "p1": cards("As", "Kd"),
        "p2": cards("Ah", "Kc"),
    }
    winners = evaluate_showdown(players, cards("2s", "3d", "4c", "5h", "6s"))
    assert set(winners) == {"p1", "p2"}


def test_showdown_rejects_duplicate_between_players():
    with pytest.raises(ValueError):
        evaluate_showdown(
            {"p1": cards("As", "Kd"), "p2": cards("As", "Qd")},
            cards("2s", "3d", "4c", "5h", "6s"),
        )
