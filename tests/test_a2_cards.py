import pytest

from engine.cards import Card, Deck, validate_holdem_hand, validate_cards


def test_deck_has_52_unique_cards():
    cards = Deck().draw(52)
    assert len(cards) == len(set(cards)) == 52


def test_seeded_deck_is_reproducible():
    a, b = Deck(seed=41), Deck(seed=41)
    a.shuffle()
    b.shuffle()
    assert a.draw(52) == b.draw(52)


def test_draw_returns_list_and_draw_one_card():
    deck = Deck(seed=1)
    assert isinstance(deck.draw(2), list)
    assert isinstance(deck.draw_one(), Card)


def test_reset_restores_same_seeded_order():
    deck = Deck(seed=7)
    deck.shuffle()
    first = deck.draw(5)
    deck.reset()
    deck.shuffle()
    assert deck.draw(5) == first


@pytest.mark.parametrize("count", [-1, 53, True, 1.5])
def test_invalid_draw_count(count):
    with pytest.raises((ValueError, TypeError)):
        Deck().draw(count)


def test_card_string_roundtrip():
    assert str(Card.from_string("10h")) == "Th"
    assert Card.from_string("As") == Card(14, "s")


def test_holdem_hand_validation():
    hole = (Card.from_string("As"), Card.from_string("Kd"))
    board = tuple(Card.from_string(x) for x in ("2h", "7c", "Ts"))
    assert validate_holdem_hand(hole, board) == (hole, board)


def test_reject_duplicate_cards():
    ace = Card.from_string("As")
    with pytest.raises(ValueError):
        validate_cards((ace, ace))


def test_reject_invalid_board_length():
    with pytest.raises(ValueError):
        validate_holdem_hand((Card(14, "s"), Card(13, "d")), (Card(2, "h"),))


def test_card_rejects_bool_rank():
    with pytest.raises(TypeError):
        Card(True, "s")
