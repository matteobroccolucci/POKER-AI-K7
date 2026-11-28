import pytest

from engine.ev import EVResult, calculate_call_ev, calculate_fold_ev, calculate_raise_ev, compare_actions


def test_call_ev_break_even_without_rake():
    result = calculate_call_ev(100, 50, 1 / 3)
    assert result.ev == pytest.approx(0.0)
    assert result.gross_ev == pytest.approx(0.0)
    assert result.rake == 0.0
    assert result.break_even_equity == pytest.approx(1 / 3)


def test_call_ev_positive_and_negative():
    assert calculate_call_ev(100, 50, 0.5).ev == pytest.approx(25.0)
    assert calculate_call_ev(100, 50, 0.2).ev == pytest.approx(-20.0)


def test_call_ev_is_incremental_and_excludes_sunk_costs():
    result = calculate_call_ev(200, 100, 0.5)
    assert result.ev == pytest.approx(50.0)


def test_call_ev_with_percentage_rake_and_cap():
    uncapped = calculate_call_ev(100, 50, 0.5, rake_percent=5)
    capped = calculate_call_ev(100, 50, 0.5, rake_percent=5, rake_cap=2)
    assert uncapped.rake == pytest.approx(7.5)
    assert capped.rake == 2.0
    assert capped.ev > uncapped.ev


def test_call_ev_rejects_rake_above_one_hundred_percent():
    with pytest.raises(ValueError, match="rake_percent"):
        calculate_call_ev(100, 50, 0.5, rake_percent=101)


def test_fold_ev_is_zero_incremental():
    assert calculate_fold_ev() == EVResult("fold", 0.0, 0.0, 0.0, None)


def test_raise_ev_includes_fold_equity():
    result = calculate_raise_ev(100, 50, 0.25, 0.5)
    called_ev = 0.25 * 200 - 50
    assert result.ev == pytest.approx(0.5 * 100 + 0.5 * called_ev)


def test_raise_ev_no_fold_equity():
    result = calculate_raise_ev(100, 50, 0.5, 0.0)
    assert result.ev == pytest.approx(50.0)


def test_raise_ev_all_fold_probability_wins_existing_pot():
    result = calculate_raise_ev(100, 50, 0.0, 1.0)
    assert result.ev == 100.0


def test_compare_actions_orders_by_ev():
    fold = calculate_fold_ev()
    call = calculate_call_ev(100, 50, 0.2)
    raise_result = calculate_raise_ev(100, 50, 0.5, 0.5)
    assert compare_actions(fold, call, raise_result) == (raise_result, fold, call)


def test_compare_actions_validates_candidates():
    with pytest.raises(ValueError, match="at least one"):
        compare_actions()
    with pytest.raises(TypeError, match="EVResult"):
        compare_actions(calculate_fold_ev(), "call")


@pytest.mark.parametrize("value", [-1, float("nan"), float("inf")])
def test_negative_or_nonfinite_amounts_rejected(value):
    with pytest.raises(ValueError):
        calculate_call_ev(value, 10, 0.5)


@pytest.mark.parametrize("equity", [-0.1, 1.1, float("nan"), float("inf")])
def test_invalid_equity_rejected(equity):
    with pytest.raises(ValueError, match="equity"):
        calculate_call_ev(100, 50, equity)


@pytest.mark.parametrize("value", [True, "10"])
def test_boolean_and_string_amounts_rejected(value):
    with pytest.raises(TypeError):
        calculate_call_ev(value, 10, 0.5)


def test_zero_call_or_raise_rejected():
    with pytest.raises(ValueError, match="call_amount"):
        calculate_call_ev(100, 0, 0.5)
    with pytest.raises(ValueError, match="raise_amount"):
        calculate_raise_ev(100, 0, 0.5, 0.2)


def test_overflow_is_reported():
    with pytest.raises(OverflowError):
        calculate_call_ev(1e308, 1e308, 0.5)


def test_invalid_raise_fold_probability_rejected():
    with pytest.raises(ValueError, match="equity"):
        calculate_raise_ev(100, 50, 0.5, 1.1)


def test_raise_rake_and_cap_are_applied_to_called_pot():
    uncapped = calculate_raise_ev(100, 50, 0.5, 0.0, rake_percent=5)
    capped = calculate_raise_ev(100, 50, 0.5, 0.0, rake_percent=5, rake_cap=3)
    assert uncapped.rake == pytest.approx(10.0)
    assert capped.rake == 3.0
