import pytest

from engine.cards import Card
from engine.conditional_ranges import action_likelihood, condition_range_on_action
from engine.ranges import parse_range


def cards(*labels):
    return tuple(Card.from_string(label) for label in labels)


def test_bet_action_shifts_mass_toward_stronger_combos():
    source = parse_range("AA, 22")
    posterior = condition_range_on_action(source, cards("3s", "7d", "9c"), "bet")
    combos = {tuple(map(str, item.cards)): item.weight for item in posterior.weighted_combos()}
    aa_weight = sum(value for combo, value in combos.items() if combo[0][0] == "A" or combo[1][0] == "A")
    two_weight = sum(value for combo, value in combos.items() if combo[0][0] == "2" and combo[1][0] == "2")
    assert aa_weight > two_weight


def test_check_action_preserves_range_but_changes_weights():
    source = parse_range("AA, KK")
    posterior = condition_range_on_action(source, cards("2s", "7d", "9c"), "check")
    assert posterior.combo_count == source.combo_count
    assert posterior.total_weight != source.total_weight


def test_blockers_remove_combinations():
    source = parse_range("AA, KK")
    posterior = condition_range_on_action(source, cards("As", "7d", "9c"), "bet")
    assert posterior.combo_count < source.combo_count


def test_action_likelihood_validation():
    with pytest.raises(ValueError):
        action_likelihood(0.5, "jam")
    with pytest.raises(ValueError):
        action_likelihood(0.5, "bet", aggression=2)
    with pytest.raises(ValueError):
        action_likelihood(1.1, "bet")


def test_range_conditioning_rejects_invalid_inputs():
    with pytest.raises(ValueError, match="flop, turn or river"):
        condition_range_on_action(parse_range("AA"), (), "bet")
    with pytest.raises(ValueError, match="unsupported action"):
        condition_range_on_action(parse_range("AA"), cards("2s", "7d", "9c"), "jam")
