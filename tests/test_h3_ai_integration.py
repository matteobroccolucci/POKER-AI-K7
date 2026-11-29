from training.human_vs_ai import HumanVsAITable
from simulation.holdem import PlayerSpec


def _players():
    return [
        PlayerSpec("hero", 100, "balanced"),
        PlayerSpec("bot1", 100, "tight"),
        PlayerSpec("bot2", 100, "aggressive"),
    ]


def test_human_vs_ai_accepts_sng_and_mtt_strategic_context():
    sng = HumanVsAITable(_players(), "hero", seed=21, tournament_format="sng")
    mtt = HumanVsAITable(
        _players(), "hero", seed=21,
        tournament_format="mtt", tournament_stage="bubble",
        ai_difficulty="advanced",
    )
    assert sng.tournament_format == "sng"
    assert mtt.tournament_format == "mtt"
    assert mtt.tournament_stage == "bubble"
    assert mtt.ai_difficulty == "advanced"


def test_invalid_strategy_configuration_is_rejected():
    import pytest

    with pytest.raises(ValueError, match="ai_difficulty"):
        HumanVsAITable(_players(), "hero", ai_difficulty="expert")
    with pytest.raises(ValueError, match="tournament_format"):
        HumanVsAITable(_players(), "hero", tournament_format="spin")
    with pytest.raises(ValueError, match="tournament_stage"):
        HumanVsAITable(_players(), "hero", tournament_stage="late_reg")


def test_integrated_strategy_runs_ai_turns_and_returns_human_control():
    table = HumanVsAITable(
        _players(), "hero", seed=42,
        ai_difficulty="intermediate",
        tournament_format="mtt",
        tournament_stage="middle",
    )
    snapshot = table.snapshot()
    assert snapshot.current_actor == "hero"
    action = "call" if "call" in snapshot.legal_actions else "check"
    after = table.act(action)
    assert after.status in {"playing", "complete"}
    if after.status == "playing":
        assert after.current_actor == "hero"
