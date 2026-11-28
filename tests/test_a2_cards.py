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


@pytest.mark.parametrize("count", [-1, 53])
def test_invalid_draw_count_values(count):
    with pytest.raises(ValueError):
        Deck().draw(count)


@pytest.mark.parametrize("count", [True, 1.5, "2", None])
def test_invalid_draw_count_types(count):
    with pytest.raises(TypeError):
        Deck().draw(count)


def test_zero_draw_does_not_change_deck():
    deck = Deck(seed=5)
    before = deck.remaining
    assert deck.draw(0) == []
    assert deck.remaining == before == 52


def test_draw_one_from_empty_deck_has_clear_error():
    deck = Deck()
    deck.draw(52)
    with pytest.raises(ValueError, match="not enough cards"):
        deck.draw_one()


@pytest.mark.parametrize("seed", [True, 1.5, "41", b"41"])
def test_invalid_seed_types(seed):
    with pytest.raises(TypeError):
        Deck(seed=seed)


def test_none_and_integer_seeds_are_valid():
    assert Deck(seed=None).remaining == 52
    assert Deck(seed=41).remaining == 52


def test_card_string_roundtrip():
    assert str(Card.from_string("10h")) == "Th"
    assert Card.from_string("As") == Card(14, "s")
    assert Card.from_string("td") == Card(10, "d")


@pytest.mark.parametrize("label", ["", "A", "10", "1h", "1Ah", "AX", "As ", " As"])
def test_invalid_card_labels(label):
    with pytest.raises(ValueError):
        Card.from_string(label)


def test_non_string_card_label_is_rejected():
    with pytest.raises(ValueError):
        Card.from_string(None)


def test_card_rank_and_suit_validation():
    with pytest.raises(TypeError):
        Card(True, "s")
    with pytest.raises(ValueError):
        Card(1, "s")
    with pytest.raises(ValueError):
        Card(14, "x")
    with pytest.raises(TypeError):
        Card(14, None)


def test_holdem_hand_validation():
    hole = (Card.from_string("As"), Card.from_string("Kd"))
    board = tuple(Card.from_string(x) for x in ("2h", "7c", "Ts"))
    assert validate_holdem_hand(hole, board) == (hole, board)


def test_reject_duplicate_cards_within_collection():
    ace = Card.from_string("As")
    with pytest.raises(ValueError, match="duplicate"):
        validate_cards((ace, ace))


def test_reject_duplicate_between_hole_and_board():
    hole = (Card.from_string("As"), Card.from_string("Kd"))
    board = (Card.from_string("2h"), Card.from_string("7c"), Card.from_string("As"))
    with pytest.raises(ValueError, match="duplicate"):
        validate_holdem_hand(hole, board)


def test_reject_non_card_items():
    with pytest.raises(TypeError):
        validate_cards((Card(14, "s"), "Kd"))


def test_reject_invalid_hole_card_count():
    with pytest.raises(ValueError, match="exactly two"):
        validate_holdem_hand((Card(14, "s"),), ())


def test_reject_invalid_board_length():
    with pytest.raises(ValueError, match="board must contain"):
        validate_holdem_hand((Card(14, "s"), Card(13, "d")), (Card(2, "h"),))
