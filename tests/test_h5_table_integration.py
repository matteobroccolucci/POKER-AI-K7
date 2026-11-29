from simulation.holdem import PlayerSpec
from training.human_vs_ai import HumanVsAITable


def test_ai_decisions_include_position_and_explanations():
    players = [
        PlayerSpec("hero", 100),
        PlayerSpec("ai1", 100, "aggressive"),
        PlayerSpec("ai2", 100, "tight"),
        PlayerSpec("ai3", 100, "balanced"),
    ]
    table = HumanVsAITable(players, "hero", button_id="ai2", seed=77)
    snapshot = table.snapshot()
    assert snapshot.ai_decisions
    decision = snapshot.ai_decisions[-1]
    assert decision.position in {"UTG", "UTG1", "MP", "HJ", "CO", "BTN", "SB", "BB"}
    assert decision.stack_bb is not None
    assert decision.rationale
    assert decision.iterations > 0


def test_ai_history_is_retained_across_hands_for_opponent_adaptation():
    players = [
        PlayerSpec("hero", 100),
        PlayerSpec("ai1", 100, "aggressive"),
        PlayerSpec("ai2", 100, "tight"),
        PlayerSpec("ai3", 100, "balanced"),
    ]
    table = HumanVsAITable(players, "hero", button_id="ai2", seed=78)
    # The AI has already made at least one decision before the human turn.
    assert table.snapshot().ai_decisions
    # History stores observed decisions by player and street, not private cards.
    observed = sum(
        count
        for streets in table._history.values()
        for actions in streets.values()
        for count in actions.values()
    )
    assert observed > 0
