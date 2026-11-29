"""Offline heads-up range and bet-sizing analysis for Hold'em training.

This is an auditable EV model, not a game-theory solver. It uses weighted
Monte Carlo range equity and explicit assumptions about fold frequency.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence

from engine.cards import Card, validate_cards
from engine.ev import EVResult, calculate_call_ev, calculate_fold_ev, calculate_raise_ev
from engine.range_equity import RangeEquityResult, calculate_range_equity
from engine.ranges import HandRange


@dataclass(frozen=True)
class BoardTexture:
    cards: int
    paired: bool
    monotone: bool
    two_tone: bool
    rainbow: bool
    connectedness: int
    high_card: int | None
    texture: str


@dataclass(frozen=True)
class SolverAction:
    label: str
    ev: float
    model: EVResult
    sizing_fraction: float | None = None
    sizing_amount: float | None = None


@dataclass(frozen=True)
class SolverSpotResult:
    equity: RangeEquityResult
    board_texture: BoardTexture
    candidates: tuple[SolverAction, ...]
    best_action: SolverAction
    range_equity: RangeEquityResult | None
    assumptions: tuple[str, ...]


def analyze_board_texture(board: Sequence[Card]) -> BoardTexture:
    community = validate_cards(board)
    if len(community) not in (0, 3, 4, 5):
        raise ValueError("board must contain 0, 3, 4 or 5 cards")
    if not community:
        return BoardTexture(0, False, False, False, False, 0, None, "preflop")
    rank_counts: dict[int, int] = {}
    suit_counts: dict[str, int] = {}
    for card in community:
        rank_counts[card.rank] = rank_counts.get(card.rank, 0) + 1
        suit_counts[card.suit] = suit_counts.get(card.suit, 0) + 1
    ranks = sorted(set(community_rank for community_rank in rank_counts))
    low_ace = sorted(set([1 if rank == 14 else rank for rank in ranks]))
    connectedness = max(
        (sum(1 for left, right in zip(window, window[1:]) if right - left <= 2)
         for window in (low_ace,)),
        default=0,
    )
    paired = any(count >= 2 for count in rank_counts.values())
    monotone = max(suit_counts.values()) >= 3
    two_tone = not monotone and sum(1 for count in suit_counts.values() if count == 2) >= 1
    rainbow = len(community) == 3 and len(suit_counts) == 3
    high_card = max(ranks)
    wet = connectedness >= 2 or monotone or two_tone
    texture = "paired" if paired else "wet" if wet else "dry"
    if monotone:
        texture += "-monotone"
    elif two_tone:
        texture += "-two-tone"
    elif rainbow:
        texture += "-rainbow"
    return BoardTexture(
        len(community), paired, monotone, two_tone, rainbow,
        connectedness, high_card, texture,
    )


def _probability(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a number")
    number = float(value)
    if not math.isfinite(number) or not 0 <= number <= 1:
        raise ValueError(f"{name} must be between 0 and 1")
    return number


def _positive(name: str, value: float, *, allow_zero: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a number")
    number = float(value)
    if not math.isfinite(number) or (number < 0 if allow_zero else number <= 0):
        raise ValueError(f"{name} must be finite and {'non-negative' if allow_zero else 'positive'}")
    return number


def _blocked_range(source: HandRange, blockers: Sequence[Card]) -> HandRange:
    result = HandRange()
    blocked = set(blockers)
    for combo in source.weighted_combos():
        if not blocked.intersection(combo.cards):
            result.add_combo(combo.cards, combo.weight)
    return result


def analyze_spot(
    hero_cards: Sequence[Card],
    villain_range: HandRange,
    board: Sequence[Card],
    *,
    pot: float,
    facing_bet: float = 0.0,
    bet_fractions: Sequence[float] = (0.33, 0.66, 1.0),
    villain_fold_to_bet: float = 0.25,
    iterations: int = 20_000,
    seed: int | None = None,
    hero_range: HandRange | None = None,
    stack: float | None = None,
    rake_percent: float = 0.0,
    rake_cap: float = 0.0,
) -> SolverSpotResult:
    """Analyze a heads-up decision from the current decision point.

    With no bet faced, compares check (showdown proxy) with pot-fraction bets.
    When facing a bet, compares fold and call. A bet candidate assumes the
    opponent either folds at the supplied frequency or calls the same amount.
    Future streets, raises after a bet, multiway pots and ICM are not modeled.
    """
    hero = validate_cards(hero_cards)
    community = validate_cards(board)
    if len(hero) != 2 or len(community) not in (0, 3, 4, 5):
        raise ValueError("expected two hero cards and a 0/3/4/5-card board")
    if len(set((*hero, *community))) != len(hero) + len(community):
        raise ValueError("duplicate cards are not allowed")
    if not isinstance(villain_range, HandRange):
        raise TypeError("villain_range must be a HandRange")
    pot_value = _positive("pot", pot, allow_zero=True)
    facing_value = _positive("facing_bet", facing_bet, allow_zero=True)
    fold_probability = _probability("villain_fold_to_bet", villain_fold_to_bet)
    rake = _positive("rake_percent", rake_percent, allow_zero=True)
    cap = _positive("rake_cap", rake_cap, allow_zero=True)
    if rake > 100:
        raise ValueError("rake_percent cannot exceed 100")
    if isinstance(iterations, bool) or not isinstance(iterations, int) or iterations <= 0:
        raise ValueError("iterations must be a positive integer")
    if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
        raise TypeError("seed must be an integer or None")
    if stack is not None:
        stack_value = _positive("stack", stack)
    else:
        stack_value = None
    if not isinstance(bet_fractions, Sequence) or isinstance(bet_fractions, (str, bytes)):
        raise TypeError("bet_fractions must be a sequence")
    fractions = tuple(_positive("bet fraction", item) for item in bet_fractions)
    if len(fractions) > 8:
        raise ValueError("at most eight bet sizes are supported")
    if len(set(fractions)) != len(fractions):
        raise ValueError("bet_fractions must be unique")

    villain = _blocked_range(villain_range, (*hero, *community))
    if villain.combo_count == 0:
        raise ValueError("villain_range has no compatible combos after blockers")
    actual_hero = HandRange()
    actual_hero.add_combo(hero)
    equity = calculate_range_equity(
        actual_hero, villain, community,
        iterations=iterations, seed=seed,
    )

    range_result = None
    if hero_range is not None:
        if not isinstance(hero_range, HandRange):
            raise TypeError("hero_range must be a HandRange")
        hero_weighted = _blocked_range(hero_range, community)
        villain_weighted = _blocked_range(villain_range, community)
        range_result = calculate_range_equity(
            hero_weighted, villain_weighted, community,
            iterations=iterations, seed=None if seed is None else seed + 1,
        )

    candidates: list[SolverAction] = []
    assumptions: list[str] = [
        "Heads-up weighted Monte Carlo equity; ties share the pot equally.",
        "No future-street betting tree or opponent re-raise response is modeled.",
    ]
    if facing_value > 0:
        fold = calculate_fold_ev()
        candidates.append(SolverAction("fold", fold.ev, fold))
        call = calculate_call_ev(
            pot_value, facing_value, equity.equity,
            rake_percent=rake, rake_cap=cap,
        )
        candidates.append(SolverAction("call", call.ev, call, sizing_amount=facing_value))
        assumptions.append("Call EV treats the supplied range equity as showdown equity.")
    else:
        check = EVResult("check", equity.equity * pot_value,
                         equity.equity * pot_value, 0.0, None)
        candidates.append(SolverAction("check", check.ev, check))
        for fraction in fractions:
            amount = pot_value * fraction
            if stack_value is not None:
                amount = min(amount, stack_value)
            if amount <= 0:
                continue
            model = calculate_raise_ev(
                pot_value, amount, equity.equity, fold_probability,
                rake_percent=rake, rake_cap=cap,
            )
            candidates.append(SolverAction(
                f"bet_{fraction:g}_pot", model.ev, model,
                sizing_fraction=fraction, sizing_amount=amount,
            ))
        assumptions.append(
            "Bet EV assumes the opponent folds at the configured frequency or calls "
            "the same amount; called equity is held constant across sizes."
        )
    ordered = tuple(sorted(candidates, key=lambda item: item.ev, reverse=True))
    return SolverSpotResult(
        equity=equity,
        board_texture=analyze_board_texture(community),
        candidates=ordered,
        best_action=ordered[0],
        range_equity=range_result,
        assumptions=tuple(assumptions),
    )
