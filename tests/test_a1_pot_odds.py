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


def test_call_must_be_positive():
    with pytest.raises(ValueError):
        calculate_pot_odds(20, 0)


def test_equity_bounds():
    with pytest.raises(ValueError):
        calculate_call_ev(20, 5, 1.01)
