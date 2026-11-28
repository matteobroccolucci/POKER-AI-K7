import math

import pytest

from engine.pot_odds import calculate_call_ev, calculate_pot_odds


def test_pot_odds_and_required_equity():
    result = calculate_pot_odds(100, 50)
    assert result.final_pot == 150
    assert result.required_equity == pytest.approx(1 / 3)
    assert result.pot_odds_ratio == 2


def test_call_ev_break_even_and_positive_negative():
    assert calculate_call_ev(100, 50, 1 / 3) == pytest.approx(0)
    assert calculate_call_ev(100, 50, 0.5) == pytest.approx(25)
    assert calculate_call_ev(100, 50, 0.1) == pytest.approx(-35)


@pytest.mark.parametrize("value", [-1, math.inf, -math.inf, math.nan])
def test_invalid_pot_values(value):
    with pytest.raises(ValueError):
        calculate_pot_odds(value, 1)


@pytest.mark.parametrize("value", [True, "5", None])
def test_invalid_types(value):
    with pytest.raises(TypeError):
        calculate_pot_odds(value, 1)


@pytest.mark.parametrize("value", [True, "5", None])
def test_invalid_call_types(value):
    with pytest.raises(TypeError):
        calculate_pot_odds(10, value)


def test_call_must_be_positive():
    for value in (0, -1):
        with pytest.raises(ValueError):
            calculate_pot_odds(20, value)


def test_zero_pot_requires_full_equity():
    result = calculate_pot_odds(0, 5)
    assert result.required_equity == 1
    assert result.pot_odds_ratio == 0
    assert calculate_call_ev(0, 5, 0) == -5
    assert calculate_call_ev(0, 5, 1) == 0


@pytest.mark.parametrize("equity", [-0.01, 1.01, math.inf, math.nan])
def test_equity_outside_valid_range(equity):
    with pytest.raises(ValueError):
        calculate_call_ev(20, 5, equity)


def test_boolean_equity_is_rejected():
    with pytest.raises(TypeError):
        calculate_call_ev(20, 5, True)


def test_huge_integer_is_rejected_cleanly():
    with pytest.raises(ValueError, match="representable"):
        calculate_pot_odds(10**400, 1)


def test_final_pot_overflow_is_rejected():
    with pytest.raises(OverflowError, match=r"pot \+ call_amount"):
        calculate_pot_odds(1e308, 1e308)


def test_pot_odds_ratio_overflow_is_rejected():
    with pytest.raises(OverflowError, match="ratio"):
        calculate_pot_odds(1e308, 1e-308)
