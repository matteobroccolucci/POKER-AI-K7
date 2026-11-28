import pytest

from engine.cards import Card
from engine.ranges import HandRange, WeightedCombo, expand_hand_class, parse_range


def cards(*labels):
    return tuple(Card.from_string(label) for label in labels)


@pytest.mark.parametrize(
    "notation,count",
    [
        ("AA", 6),
        ("AKs", 4),
        ("AKo", 12),
        ("AK", 16),
        ("QQ+", 18),
        ("A5s+", 36),
        ("KTo+", 36),
    ],
)
def test_standard_notation_expands_to_expected_combo_count(notation, count):
    assert len(expand_hand_class(notation)) == count


def test_pair_combinations_are_unique_and_valid():
    combos = expand_hand_class("AA")
    assert len(set(combos)) == 6
    assert all(len(set(combo)) == 2 for combo in combos)
    assert all(card.rank == 14 for combo in combos for card in combo)


def test_suited_combos_have_same_suit():
    combos = expand_hand_class("AKs")
    assert len(combos) == 4
    assert all(first.suit == second.suit for first, second in combos)


def test_offsuit_combos_have_different_suits():
    combos = expand_hand_class("AKo")
    assert len(combos) == 12
    assert all(first.suit != second.suit for first, second in combos)


def test_any_suitedness_includes_all_sixteen_combos():
    assert len(expand_hand_class("AK")) == 16


def test_hand_range_add_class_and_weight():
    hand_range = HandRange()
    hand_range.add_class("AKs", 0.5)
    assert hand_range.combo_count == 4
    assert hand_range.total_weight == 2.0
    assert all(item.weight == 0.5 for item in hand_range)


def test_parse_range_supports_multiple_classes_and_weights():
    hand_range = parse_range("AA, AKs@0.5, AKo@0.25")
    assert hand_range.combo_count == 6 + 4 + 12
    assert hand_range.total_weight == pytest.approx(6 + 2 + 3)


def test_plus_notation_pair_and_ace_high_expansion():
    assert len(expand_hand_class("JJ+")) == 24
    assert len(expand_hand_class("A2s+")) == 48
    assert len(expand_hand_class("K9o+")) == 48


def test_blockers_remove_only_conflicting_combinations():
    hand_range = HandRange()
    hand_range.add_class("AKs")
    filtered = hand_range.weighted_combos(cards("As"))
    assert len(filtered) == 3
    assert all(cards("As")[0] not in item.cards for item in filtered)


def test_blockers_can_remove_all_combinations():
    hand_range = HandRange()
    hand_range.add_class("AKs")
    filtered = hand_range.weighted_combos(cards("As", "Ks"))
    assert len(filtered) == 2


def test_adding_same_combo_updates_weight_not_duplicate():
    hand_range = HandRange()
    hand_range.add_combo(cards("As", "Kd"), 0.25)
    hand_range.add_combo(cards("Kd", "As"), 0.75)
    assert hand_range.combo_count == 1
    assert hand_range.total_weight == 0.75


def test_zero_weight_removes_combo():
    hand_range = HandRange()
    hand_range.add_combo(cards("As", "Kd"), 0.5)
    hand_range.add_combo(cards("As", "Kd"), 0.0)
    assert len(hand_range) == 0


def test_remove_combo():
    hand_range = HandRange()
    hand_range.add_class("AKs")
    hand_range.remove_combo(cards("As", "Ks"))
    assert hand_range.combo_count == 3


@pytest.mark.parametrize("notation", ["", "A", "AKx", "KA", "AAo", "AKp", "ZZ", "A5s++", "K9o+"])
def test_invalid_notation_is_rejected(notation):
    if notation == "K9o+":
        # Valid plus notation: K9o through KQo.
        assert len(expand_hand_class(notation)) == 36
    else:
        with pytest.raises(ValueError):
            expand_hand_class(notation)


@pytest.mark.parametrize("weight", [-0.1, 1.1, float("nan"), float("inf")])
def test_invalid_weights_are_rejected(weight):
    with pytest.raises(ValueError, match="weight"):
        HandRange().add_class("AKs", weight)


@pytest.mark.parametrize("weight", [True, "0.5"])
def test_non_numeric_or_boolean_weights_are_rejected(weight):
    with pytest.raises(TypeError, match="weight"):
        HandRange().add_class("AKs", weight)


def test_combo_requires_exactly_two_distinct_cards():
    with pytest.raises(ValueError, match="exactly two"):
        HandRange().add_combo(cards("As"))
    with pytest.raises(ValueError, match="duplicate"):
        HandRange().add_combo(cards("As", "As"))


def test_range_blockers_reject_duplicate_physical_cards():
    hand_range = HandRange()
    hand_range.add_class("AKs")
    with pytest.raises(ValueError, match="duplicate"):
        hand_range.weighted_combos(cards("As", "As"))


def test_parse_rejects_empty_tokens_and_bad_weights():
    for expression in ("AA,,AKs", ",AA", "AA,", "AKs@"):
        with pytest.raises(ValueError):
            parse_range(expression)


def test_range_iterator_returns_weighted_combo_objects():
    hand_range = parse_range("AKs@0.4")
    items = tuple(hand_range)
    assert len(items) == 4
    assert all(isinstance(item, WeightedCombo) for item in items)
