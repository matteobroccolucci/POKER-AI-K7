"""Tournament-aware, offline AI decision policy for training tables."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import math
from typing import Literal, Mapping, Sequence

from engine.cards import Card, validate_cards
from engine.ev import calculate_call_ev
from engine.monte_carlo import calculate_monte_carlo_equity
from simulation.tournament import calculate_icm

Difficulty = Literal["beginner", "intermediate", "advanced"]
TournamentFormat = Literal["cash", "sng", "mtt"]
TournamentStage = Literal["early", "middle", "bubble", "final_table"]
Profile = Literal["tight", "balanced", "aggressive", "calling_station", "random"]
Action = Literal["fold", "check", "call", "bet", "raise", "all_in"]


@dataclass(frozen=True)
class StrategyDecision:
    """Auditable decision output; equity is an estimate, not a guarantee."""

    action: Action
    raise_to: Decimal | None
    equity: float
    required_equity: float
    call_ev: float | None
    iterations: int
    rationale: str
    difficulty: str
    tournament_format: str
    tournament_stage: str


def _decimal(name: str, value: Decimal | int | float | str) -> Decimal:
    if isinstance(value, bool):
        raise TypeError(f"{name} must be a numeric amount")
    try:
        result = Decimal(str(value))
    except Exception:
        raise ValueError(f"{name} must be a valid amount") from None
    if not result.is_finite() or result < 0:
        raise ValueError(f"{name} must be finite and non-negative")
    return result



def _icm_hero_value(stacks: Mapping[str, Decimal], payouts: Sequence[Decimal], player_id: str) -> Decimal:
    active = {name: amount for name, amount in stacks.items() if amount > 0}
    if not active or player_id not in active:
        return Decimal("0")
    return calculate_icm(active, payouts[:len(active)]).as_dict()[player_id]


def _distribute_pro_rata(
    stacks: dict[str, Decimal], recipients: Sequence[str], amount: Decimal
) -> None:
    if amount <= 0 or not recipients:
        return
    total = sum((stacks[name] for name in recipients), Decimal("0"))
    if total <= 0:
        share = amount / Decimal(len(recipients))
        for index, name in enumerate(recipients):
            stacks[name] += share
        return
    remaining = amount
    for index, name in enumerate(recipients):
        share = remaining if index == len(recipients) - 1 else amount * stacks[name] / total
        stacks[name] += share
        remaining -= share


def _calculate_icm_call_ev(
    stacks_input: Mapping[str, Decimal | int | float | str],
    payouts_input: Sequence[Decimal | int | float | str],
    player_id: str,
    pot: Decimal,
    call: Decimal,
    win_probability: float,
    tie_probability: float,
    loss_probability: float,
    equity: float,
) -> float | None:
    """Approximate ICM call EV; pot transfers to opponents pro-rata on fold/loss.

    Exact ICM payouts are calculated for each modeled outcome. Pot ownership
    is approximated because the decision context does not carry every
    opponent's contribution and side-pot eligibility.
    """
    try:
        stacks = {name: _decimal(f"icm_stacks[{name}]", value) for name, value in stacks_input.items()}
        if any(value <= 0 for value in stacks.values()) or player_id not in stacks:
            return None
        payouts = tuple(_decimal("icm_payout", value) for value in payouts_input)
        if not payouts or len(payouts) > len(stacks):
            return None
        hero = stacks[player_id]
        opponents = [name for name in stacks if name != player_id]
        if not opponents or hero <= call:
            return None
        # The exact ICM implementation is intentionally bounded to final-table/SNG fields.
        if len(stacks) > 9:
            return None

        fold_state = dict(stacks)
        _distribute_pro_rata(fold_state, opponents, pot)
        fold_value = _icm_hero_value(fold_state, payouts, player_id)

        win_state = dict(stacks)
        win_state[player_id] += pot
        win_value = _icm_hero_value(win_state, payouts, player_id)

        loss_state = dict(stacks)
        loss_state[player_id] -= call
        _distribute_pro_rata(loss_state, opponents, pot + call)
        loss_value = _icm_hero_value(loss_state, payouts, player_id)

        tie_share = max(0.0, min(1.0, (equity - win_probability) / tie_probability)) if tie_probability else 0.0
        tie_state = dict(stacks)
        hero_share = Decimal(str(tie_share)) * (pot + call)
        tie_state[player_id] = tie_state[player_id] - call + hero_share
        _distribute_pro_rata(tie_state, opponents, (pot + call) - hero_share)
        tie_value = _icm_hero_value(tie_state, payouts, player_id)

        expected = (
            Decimal(str(win_probability)) * win_value
            + Decimal(str(tie_probability)) * tie_value
            + Decimal(str(loss_probability)) * loss_value
        )
        return float(expected - fold_value)
    except (ValueError, TypeError, ArithmeticError, KeyError):
        return None


def choose_ai_action(
    hole_cards: Sequence[Card],
    board: Sequence[Card],
    *,
    pot: Decimal | int | float | str,
    call_amount: Decimal | int | float | str,
    stack: Decimal | int | float | str,
    street_committed: Decimal | int | float | str,
    current_bet: Decimal | int | float | str,
    min_raise: Decimal | int | float | str,
    can_raise: bool,
    opponent_count: int,
    difficulty: Difficulty = "intermediate",
    profile: Profile = "balanced",
    tournament_format: TournamentFormat = "sng",
    tournament_stage: TournamentStage = "middle",
    seed: int | None = None,
    icm_stacks: Mapping[str, Decimal | int | float | str] | None = None,
    icm_payouts: Sequence[Decimal | int | float | str] | None = None,
    player_id: str | None = None,
) -> StrategyDecision:
    """Choose a legal training action using Monte Carlo equity and call EV.

    Bubble/final-table adjustments are conservative heuristics, not a full
    ICM calculation. This function never reads a live poker client.
    """
    hero = validate_cards(hole_cards)
    community = validate_cards(board)
    if len(hero) != 2 or len(community) not in (0, 3, 4, 5):
        raise ValueError("expected two hole cards and a 0/3/4/5-card board")
    if len(set((*hero, *community))) != len(hero) + len(community):
        raise ValueError("duplicate cards are not allowed")
    if difficulty not in {"beginner", "intermediate", "advanced"}:
        raise ValueError("unsupported difficulty")
    if profile not in {"tight", "balanced", "aggressive", "calling_station", "random"}:
        raise ValueError("unsupported profile")
    if tournament_format not in {"cash", "sng", "mtt"}:
        raise ValueError("unsupported tournament_format")
    if tournament_stage not in {"early", "middle", "bubble", "final_table"}:
        raise ValueError("unsupported tournament_stage")
    if isinstance(opponent_count, bool) or not isinstance(opponent_count, int) or not 1 <= opponent_count <= 8:
        raise ValueError("opponent_count must be between 1 and 8")
    if not isinstance(can_raise, bool):
        raise TypeError("can_raise must be a boolean")
    if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
        raise TypeError("seed must be an integer or None")

    pot_value = _decimal("pot", pot)
    call_value = _decimal("call_amount", call_amount)
    stack_value = _decimal("stack", stack)
    committed_value = _decimal("street_committed", street_committed)
    current_bet_value = _decimal("current_bet", current_bet)
    min_raise_value = _decimal("min_raise", min_raise)
    if stack_value <= 0 or call_value > stack_value:
        raise ValueError("call amount cannot exceed a positive stack")
    if committed_value > current_bet_value and current_bet_value > 0:
        raise ValueError("street contribution cannot exceed current bet")

    iterations = {"beginner": 80, "intermediate": 180, "advanced": 360}[difficulty]
    equity_result = calculate_monte_carlo_equity(
        hero, community, opponent_count=opponent_count,
        iterations=iterations, seed=seed,
    )
    equity = equity_result.equity
    price = float(call_value / (pot_value + call_value)) if call_value else 0.0
    icm_call_ev = None
    if (
        call_value > 0 and icm_stacks is not None and icm_payouts is not None
        and player_id is not None and player_id in icm_stacks
        and 2 <= len(icm_stacks) <= 9
    ):
        icm_call_ev = _calculate_icm_call_ev(
            icm_stacks, icm_payouts, player_id, pot_value, call_value,
            equity_result.win_probability, equity_result.tie_probability,
            equity_result.loss_probability, equity_result.equity,
        )
    profile_adjustment = {
        "tight": 0.045, "balanced": 0.0, "aggressive": -0.025,
        "calling_station": -0.065, "random": 0.015,
    }[profile]
    format_adjustment = {"cash": 0.0, "sng": 0.015, "mtt": 0.025}[tournament_format]
    stage_adjustment = {
        "early": 0.0, "middle": 0.015, "bubble": 0.075, "final_table": 0.09,
    }[tournament_stage]
    if tournament_format == "cash":
        stage_adjustment = 0.0
    risk_adjustment = profile_adjustment + format_adjustment + stage_adjustment
    required = min(0.98, price + risk_adjustment) if call_value else 0.0
    call_ev = None
    if call_value > 0:
        call_ev = calculate_call_ev(float(pot_value), float(call_value), equity).ev
        if icm_call_ev is not None and icm_call_ev <= 0:
            return StrategyDecision(
                "fold", None, equity, required, call_ev, iterations,
                "Fold: il valore atteso ICM della chiamata non supera quello del fold.",
                difficulty, tournament_format, tournament_stage,
            )
        if equity < required or call_ev < 0 and equity < price + max(0.02, risk_adjustment):
            return StrategyDecision(
                "fold", None, equity, required, call_ev, iterations,
                "Fold: equity stimata insufficiente rispetto al prezzo e al rischio del torneo.",
                difficulty, tournament_format, tournament_stage,
            )

        raise_threshold = min(0.98, max(required + 0.16, 0.68) + (0.04 if profile == "tight" else 0.0))
        if can_raise and stack_value > call_value and equity >= raise_threshold:
            raise_size = max(min_raise_value, pot_value / 2)
            target = min(current_bet_value + raise_size, committed_value + stack_value)
            if target > current_bet_value:
                action: Action = "all_in" if target == committed_value + stack_value and target - current_bet_value < min_raise_value else "raise"
                return StrategyDecision(
                    action, target, equity, required, call_ev, iterations,
                    "Rilancio: equity stimata nettamente superiore alla soglia richiesta.",
                    difficulty, tournament_format, tournament_stage,
                )
        return StrategyDecision(
            "call", None, equity, required, call_ev, iterations,
            "Call: equity stimata sufficiente rispetto al prezzo della chiamata.",
            difficulty, tournament_format, tournament_stage,
        )

    bet_threshold = {
        "beginner": 0.67, "intermediate": 0.63, "advanced": 0.60,
    }[difficulty] + profile_adjustment + format_adjustment + stage_adjustment
    if can_raise and equity >= bet_threshold and stack_value > 0:
        target = min(
            max(min_raise_value, pot_value / 2),
            committed_value + stack_value,
        )
        if target > current_bet_value:
            action = "all_in" if target == committed_value + stack_value and target - current_bet_value < min_raise_value else "bet"
            return StrategyDecision(
                action, target, equity, required, None, iterations,
                "Bet: equity stimata e profilo di rischio giustificano una puntata di valore.",
                difficulty, tournament_format, tournament_stage,
            )
    return StrategyDecision(
        "check", None, equity, required, None, iterations,
        "Check: nessuna puntata con valore atteso sufficientemente convincente.",
        difficulty, tournament_format, tournament_stage,
    )
