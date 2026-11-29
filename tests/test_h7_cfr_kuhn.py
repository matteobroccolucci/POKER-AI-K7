import pytest

from engine.cfr_kuhn import evaluate_kuhn_strategy, train_kuhn_cfr


def test_cfr_kuhn_converges_toward_known_game_value():
    result = train_kuhn_cfr(100_000)
    assert result.iterations == 100_000
    assert result.player_zero_value == pytest.approx(-1 / 18, abs=0.025)


def test_average_strategy_is_valid_and_evaluable():
    result = train_kuhn_cfr(20_000)
    strategy = result.as_dict()
    assert strategy
    assert all(len(probabilities) == 2 for probabilities in strategy.values())
    assert all(sum(probabilities) == pytest.approx(1.0) for probabilities in strategy.values())
    value = evaluate_kuhn_strategy(strategy)
    assert -0.2 < value < 0.2


def test_cfr_rejects_invalid_iteration_counts():
    with pytest.raises(ValueError):
        train_kuhn_cfr(0)
    with pytest.raises(ValueError):
        train_kuhn_cfr(2_000_001)
    with pytest.raises(TypeError):
        train_kuhn_cfr(True)


def test_strategy_validation():
    with pytest.raises(ValueError, match="missing strategy"):
        evaluate_kuhn_strategy({})
    with pytest.raises(ValueError, match="sum to 1"):
        evaluate_kuhn_strategy({"J": (0.2, 0.2)})
