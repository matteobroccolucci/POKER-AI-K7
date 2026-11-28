import pytest

from engine.hand_review import DecisionHistory, DecisionRecord, ReviewSummary


def record(
    hand_id="h1",
    street="flop",
    chosen="call",
    recommended="call",
    fold_ev=0.0,
    call_ev=5.0,
    raise_ev=None,
    realized=8.0,
):
    return DecisionRecord(
        hand_id=hand_id,
        street=street,
        chosen_action=chosen,
        recommended_action=recommended,
        fold_ev=fold_ev,
        call_ev=call_ev,
        raise_ev=raise_ev,
        realized_net=realized,
    )


def test_record_calculates_chosen_and_best_ev_and_regret():
    item = record(chosen="call", recommended="raise", call_ev=3, raise_ev=8)
    assert item.chosen_ev == 3
    assert item.best_available_ev == 8
    assert item.decision_regret == 5
    assert item.followed_recommendation is False


def test_record_raise_requires_raise_ev():
    with pytest.raises(ValueError, match="raise_ev is required"):
        record(chosen="raise")


def test_decision_regret_never_negative():
    item = record(chosen="raise", recommended="raise", call_ev=1, raise_ev=10)
    assert item.decision_regret == 0


def test_history_add_and_retrieve_immutable_snapshot():
    history = DecisionHistory()
    first = record()
    history.add(first)
    assert len(history) == 1
    assert history.records() == (first,)


def test_duplicate_hand_ids_rejected():
    history = DecisionHistory()
    history.add(record())
    with pytest.raises(ValueError, match="duplicate hand_id"):
        history.add(record())


def test_extend_is_atomic_for_duplicate_or_invalid_records():
    history = DecisionHistory()
    history.add(record("existing"))
    with pytest.raises(ValueError, match="duplicate"):
        history.extend([record("new"), record("existing")])
    assert len(history) == 1


def test_extend_rejects_non_sequence_and_invalid_items():
    history = DecisionHistory()
    with pytest.raises(TypeError, match="sequence"):
        history.extend(iter([record()]))
    with pytest.raises(TypeError, match="DecisionRecord"):
        history.extend(["not a record"])


def test_review_aggregates_realized_results_ev_and_regret():
    history = DecisionHistory()
    history.extend([
        record("h1", chosen="call", recommended="raise", call_ev=3, raise_ev=8, realized=12),
        record("h2", chosen="fold", recommended="fold", fold_ev=0, call_ev=-2, realized=-1),
        record("h3", chosen="call", recommended="call", call_ev=4, realized=None),
    ])
    summary = history.review()
    assert summary == ReviewSummary(
        hands=3,
        decisions_with_outcome=2,
        followed_recommendation=2,
        total_realized_net=11,
        total_chosen_ev=7,
        total_best_ev=12,
        total_decision_regret=5,
        average_decision_regret=pytest.approx(5 / 3),
        action_counts=(("fold", 1), ("call", 2), ("raise", 0)),
    )


def test_review_can_filter_by_street():
    history = DecisionHistory()
    history.add(record("pre", "preflop"))
    history.add(record("flop", "flop"))
    summary = history.review(street="PREFLOP")
    assert summary.hands == 1
    assert summary.total_realized_net == 8


def test_empty_review_returns_zero_summary():
    summary = DecisionHistory().review()
    assert summary.hands == 0
    assert summary.average_decision_regret == 0.0
    assert summary.action_counts == (("fold", 0), ("call", 0), ("raise", 0))


@pytest.mark.parametrize("street", ["", "riverx", "turn "])
def test_invalid_street_rejected(street):
    with pytest.raises(ValueError, match="street"):
        record(street=street)


@pytest.mark.parametrize("value", [True, "1", float("nan"), float("inf")])
def test_invalid_ev_values_rejected(value):
    with pytest.raises((TypeError, ValueError)):
        record(call_ev=value)


@pytest.mark.parametrize("action", ["check", "all-in", ""])
def test_invalid_actions_rejected(action):
    with pytest.raises(ValueError, match="chosen_action"):
        record(chosen=action)


def test_invalid_notes_type_rejected():
    with pytest.raises(TypeError, match="notes"):
        DecisionRecord("h1", "flop", "call", "call", 0, 1, notes=3)


def test_review_filter_type_and_value_validation():
    history = DecisionHistory()
    with pytest.raises(TypeError, match="street filter"):
        history.review(street=3)
    with pytest.raises(ValueError, match="street filter"):
        history.review(street="showdown")
