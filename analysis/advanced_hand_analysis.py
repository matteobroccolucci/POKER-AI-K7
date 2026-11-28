"""Offline advanced statistics for imported poker hand histories.

Metrics are derived only from actions explicitly present in imported text.
No live-table access, opponent-card inference, or real-time advice is performed.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Iterable

from analysis.hand_history import ImportedAction, ImportedHand


@dataclass(frozen=True)
class Rate:
    """A rate with its numerator and opportunity denominator."""

    numerator: int
    opportunities: int

    @property
    def value(self) -> float | None:
        if self.opportunities == 0:
            return None
        return self.numerator / self.opportunities


@dataclass(frozen=True)
class StreetActionSummary:
    street: str
    bets: int
    raises: int
    calls: int
    folds: int
    checks: int

    @property
    def aggressive_actions(self) -> int:
        return self.bets + self.raises

    @property
    def aggression_factor(self) -> float | None:
        if self.calls == 0:
            return None
        return self.aggressive_actions / self.calls

    @property
    def aggression_frequency(self) -> float | None:
        denominator = self.aggressive_actions + self.calls + self.folds
        if denominator == 0:
            return None
        return self.aggressive_actions / denominator


@dataclass(frozen=True)
class AdvancedPlayerSummary:
    player_id: str
    hands: int
    vpip_hands: int
    pfr_hands: int
    vpip: Rate
    pfr: Rate
    three_bet: Rate
    four_bet: Rate
    fold_to_three_bet: Rate
    cold_calls: int
    flop_cbet: Rate
    turn_cbet: Rate
    river_cbet: Rate
    fold_to_flop_cbet: Rate
    fold_to_turn_cbet: Rate
    fold_to_river_cbet: Rate
    postflop_aggression_factor: float | None
    postflop_aggression_frequency: float | None
    net: Decimal
    streets: tuple[StreetActionSummary, ...]


@dataclass(frozen=True)
class AdvancedPositionSummary:
    position: str
    hands: int
    vpip: Rate
    pfr: Rate
    three_bet: Rate
    four_bet: Rate
    fold_to_three_bet: Rate
    cold_calls: int
    flop_cbet: Rate
    turn_cbet: Rate
    river_cbet: Rate
    fold_to_flop_cbet: Rate
    fold_to_turn_cbet: Rate
    fold_to_river_cbet: Rate
    postflop_aggression_factor: float | None
    postflop_aggression_frequency: float | None
    net: Decimal


@dataclass(frozen=True)
class AdvancedHandAnalysis:
    hands_analyzed: int
    players: tuple[AdvancedPlayerSummary, ...]
    positions: tuple[AdvancedPositionSummary, ...]


@dataclass
class _StreetCounts:
    bets: int = 0
    raises: int = 0
    calls: int = 0
    folds: int = 0
    checks: int = 0


@dataclass
class _Accumulator:
    hands: int = 0
    vpip_hands: int = 0
    pfr_hands: int = 0
    three_bet_opportunities: int = 0
    three_bets: int = 0
    four_bet_opportunities: int = 0
    four_bets: int = 0
    fold_to_three_bet_opportunities: int = 0
    folds_to_three_bet: int = 0
    cold_calls: int = 0
    flop_cbet_opportunities: int = 0
    flop_cbets: int = 0
    turn_cbet_opportunities: int = 0
    turn_cbets: int = 0
    river_cbet_opportunities: int = 0
    river_cbets: int = 0
    fold_to_flop_cbet_opportunities: int = 0
    folds_to_flop_cbet: int = 0
    fold_to_turn_cbet_opportunities: int = 0
    folds_to_turn_cbet: int = 0
    fold_to_river_cbet_opportunities: int = 0
    folds_to_river_cbet: int = 0
    net: Decimal = Decimal("0")
    streets: dict[str, _StreetCounts] = field(
        default_factory=lambda: {
            street: _StreetCounts() for street in ("preflop", "flop", "turn", "river")
        }
    )

    def add_actions(self, actions: Iterable[ImportedAction]) -> None:
        for action in actions:
            counts = self.streets.get(action.street)
            if counts is None:
                continue
            if action.action == "bet":
                counts.bets += 1
            elif action.action == "raise":
                counts.raises += 1
            elif action.action == "call":
                counts.calls += 1
            elif action.action == "fold":
                counts.folds += 1
            elif action.action == "check":
                counts.checks += 1

    def postflop_counts(self) -> tuple[int, int, int, int]:
        streets = (self.streets["flop"], self.streets["turn"], self.streets["river"])
        aggressive = sum(item.bets + item.raises for item in streets)
        calls = sum(item.calls for item in streets)
        folds = sum(item.folds for item in streets)
        checks = sum(item.checks for item in streets)
        return aggressive, calls, folds, checks

    def aggression_factor(self) -> float | None:
        aggressive, calls, _, _ = self.postflop_counts()
        return None if calls == 0 else aggressive / calls

    def aggression_frequency(self) -> float | None:
        aggressive, calls, folds, _ = self.postflop_counts()
        denominator = aggressive + calls + folds
        return None if denominator == 0 else aggressive / denominator

    def street_summaries(self) -> tuple[StreetActionSummary, ...]:
        return tuple(
            StreetActionSummary(
                street,
                self.streets[street].bets,
                self.streets[street].raises,
                self.streets[street].calls,
                self.streets[street].folds,
                self.streets[street].checks,
            )
            for street in ("preflop", "flop", "turn", "river")
        )


def _rate(numerator: int, opportunities: int) -> Rate:
    return Rate(numerator, opportunities)


def _cbet_opportunity(
    actions: tuple[ImportedAction, ...],
    aggressor: str | None,
) -> tuple[bool, bool]:
    """Return (opportunity, bet made) for the preflop aggressor on a street."""
    if aggressor is None:
        return False, False
    for action in actions:
        if action.player_id == aggressor:
            # A check after checks is a missed c-bet opportunity; a bet is a hit.
            if action.action in {"check", "bet"}:
                return True, action.action == "bet"
            return False, False
        if action.action in {"bet", "raise"}:
            # Someone bet before the preflop aggressor acted: no c-bet opportunity.
            return False, False
    return False, False


def _cbet_responses(
    actions: tuple[ImportedAction, ...],
    aggressor: str | None,
) -> tuple[ImportedAction, ...]:
    """Return opponents' first recorded responses to a c-bet, before a raise."""
    if aggressor is None:
        return ()
    for index, action in enumerate(actions):
        if action.player_id == aggressor and action.action == "bet":
            responses: list[ImportedAction] = []
            for response in actions[index + 1:]:
                if response.player_id == aggressor:
                    continue
                if response.action in {"fold", "call", "raise"}:
                    responses.append(response)
                    if response.action == "raise":
                        break
            return tuple(responses)
    return ()


def _build_player_summary(player_id: str, item: _Accumulator) -> AdvancedPlayerSummary:
    return AdvancedPlayerSummary(
        player_id=player_id,
        hands=item.hands,
        vpip_hands=item.vpip_hands,
        pfr_hands=item.pfr_hands,
        vpip=_rate(item.vpip_hands, item.hands),
        pfr=_rate(item.pfr_hands, item.hands),
        three_bet=_rate(item.three_bets, item.three_bet_opportunities),
        four_bet=_rate(item.four_bets, item.four_bet_opportunities),
        fold_to_three_bet=_rate(
            item.folds_to_three_bet, item.fold_to_three_bet_opportunities
        ),
        cold_calls=item.cold_calls,
        flop_cbet=_rate(item.flop_cbets, item.flop_cbet_opportunities),
        turn_cbet=_rate(item.turn_cbets, item.turn_cbet_opportunities),
        river_cbet=_rate(item.river_cbets, item.river_cbet_opportunities),
        fold_to_flop_cbet=_rate(
            item.folds_to_flop_cbet, item.fold_to_flop_cbet_opportunities
        ),
        fold_to_turn_cbet=_rate(
            item.folds_to_turn_cbet, item.fold_to_turn_cbet_opportunities
        ),
        fold_to_river_cbet=_rate(
            item.folds_to_river_cbet, item.fold_to_river_cbet_opportunities
        ),
        postflop_aggression_factor=item.aggression_factor(),
        postflop_aggression_frequency=item.aggression_frequency(),
        net=item.net,
        streets=item.street_summaries(),
    )


def analyze_hand_histories(
    hands: Iterable[ImportedHand],
    *,
    player_id: str | None = None,
) -> AdvancedHandAnalysis:
    """Analyze preflop, postflop and position metrics from offline imported hands.

    Opportunity denominators are based on recorded actions: for example, a
    three-bet opportunity is counted when a player acts facing an opening raise.
    A continuation-bet opportunity is counted when the preflop aggressor acts
    on a street before any opponent has bet. Unobserved actions are not inferred.
    """
    materialized = tuple(hands)
    if any(not isinstance(hand, ImportedHand) for hand in materialized):
        raise TypeError("hands must contain ImportedHand objects")
    if player_id is not None and (not isinstance(player_id, str) or not player_id):
        raise ValueError("player_id must be a non-empty string or None")

    player_totals: dict[str, _Accumulator] = defaultdict(_Accumulator)
    position_totals: dict[str, _Accumulator] = defaultdict(_Accumulator)

    for hand in materialized:
        participants = hand.players
        selected = (player_id,) if player_id is not None else participants
        actions_by_street: dict[str, list[ImportedAction]] = defaultdict(list)
        for action in hand.actions:
            actions_by_street[action.street].append(action)

        for name in selected:
            if name not in participants:
                continue
            stats = player_totals[name]
            stats.hands += 1
            player_actions = tuple(action for action in hand.actions if action.player_id == name)
            stats.add_actions(player_actions)
            preflop = tuple(
                action for action in actions_by_street["preflop"]
                if action.player_id == name
            )
            if any(action.action in {"call", "bet", "raise"} for action in preflop):
                stats.vpip_hands += 1
            if any(action.action == "raise" for action in preflop):
                stats.pfr_hands += 1
            stats.net += hand.net_results.get(name, Decimal("0"))

            position = hand.position_of(name)
            if position is not None:
                position_totals[position].hands += 1
                position_stats = position_totals[position]
                position_stats.add_actions(player_actions)
                if any(action.action in {"call", "bet", "raise"} for action in preflop):
                    position_stats.vpip_hands += 1
                if any(action.action == "raise" for action in preflop):
                    position_stats.pfr_hands += 1
                position_stats.net += hand.net_results.get(name, Decimal("0"))

        # Derive preflop raise opportunities in chronological action order.
        preflop_actions = actions_by_street["preflop"]
        raise_count = 0
        opener: str | None = None
        three_bettor: str | None = None
        blind_posters = {
            action.player_id for action in preflop_actions
            if action.action in {"small_blind", "big_blind"}
        }
        voluntary_seen: set[str] = set()
        for action in preflop_actions:
            actor = action.player_id
            tracked = actor in selected and actor in participants
            position = hand.position_of(actor) if tracked else None
            if tracked and raise_count == 1 and actor != opener and action.action in {"fold", "call", "raise"}:
                player_totals[actor].three_bet_opportunities += 1
                if position is not None:
                    position_totals[position].three_bet_opportunities += 1
            elif tracked and raise_count == 2 and actor != three_bettor and action.action in {"fold", "call", "raise"}:
                player_totals[actor].fold_to_three_bet_opportunities += 1
                player_totals[actor].four_bet_opportunities += 1
                if position is not None:
                    position_totals[position].fold_to_three_bet_opportunities += 1
                    position_totals[position].four_bet_opportunities += 1
                if action.action == "fold":
                    player_totals[actor].folds_to_three_bet += 1
                    if position is not None:
                        position_totals[position].folds_to_three_bet += 1
                if action.action == "raise":
                    player_totals[actor].four_bets += 1
                    if position is not None:
                        position_totals[position].four_bets += 1

            if tracked and action.action == "call" and raise_count == 1 and actor not in blind_posters:
                if actor not in voluntary_seen:
                    player_totals[actor].cold_calls += 1
                    if position is not None:
                        position_totals[position].cold_calls += 1
            if action.action in {"call", "bet", "raise"}:
                voluntary_seen.add(actor)
            if tracked and action.action == "raise":
                if raise_count == 1:
                    player_totals[actor].three_bets += 1
                    if position is not None:
                        position_totals[position].three_bets += 1
                raise_count += 1
                if raise_count == 1:
                    opener = actor
                elif raise_count == 2:
                    three_bettor = actor

        # Continuation bets: first preflop raiser who acts before any bet.
        preflop_raiser = next(
            (action.player_id for action in reversed(preflop_actions)
             if action.action == "raise"),
            None,
        )
        previous_cbet = False
        for street, opp_field, hit_field in (
            ("flop", "flop_cbet_opportunities", "flop_cbets"),
            ("turn", "turn_cbet_opportunities", "turn_cbets"),
            ("river", "river_cbet_opportunities", "river_cbets"),
        ):
            if street != "flop" and not previous_cbet:
                continue
            street_actions = tuple(actions_by_street[street])
            opportunity, hit = _cbet_opportunity(street_actions, preflop_raiser)
            if opportunity and preflop_raiser is not None and preflop_raiser in selected:
                player_totals[preflop_raiser].__dict__[opp_field] += 1
                position = hand.position_of(preflop_raiser)
                if position is not None:
                    position_totals[position].__dict__[opp_field] += 1
                if hit:
                    player_totals[preflop_raiser].__dict__[hit_field] += 1
                    if position is not None:
                        position_totals[position].__dict__[hit_field] += 1
            previous_cbet = hit
            if hit:
                response_opp_field = f"fold_to_{street}_cbet_opportunities"
                response_fold_field = f"folds_to_{street}_cbet"
                for response in _cbet_responses(street_actions, preflop_raiser):
                    actor = response.player_id
                    if actor not in selected or actor not in participants:
                        continue
                    player_totals[actor].__dict__[response_opp_field] += 1
                    position = hand.position_of(actor)
                    if position is not None:
                        position_totals[position].__dict__[response_opp_field] += 1
                    if response.action == "fold":
                        player_totals[actor].__dict__[response_fold_field] += 1
                        if position is not None:
                            position_totals[position].__dict__[response_fold_field] += 1

    players = tuple(
        _build_player_summary(name, stats)
        for name, stats in sorted(player_totals.items())
        if stats.hands
    )
    positions = tuple(
        AdvancedPositionSummary(
            position=position,
            hands=stats.hands,
            vpip=_rate(stats.vpip_hands, stats.hands),
            pfr=_rate(stats.pfr_hands, stats.hands),
            three_bet=_rate(stats.three_bets, stats.three_bet_opportunities),
            four_bet=_rate(stats.four_bets, stats.four_bet_opportunities),
            fold_to_three_bet=_rate(
                stats.folds_to_three_bet, stats.fold_to_three_bet_opportunities
            ),
            cold_calls=stats.cold_calls,
            flop_cbet=_rate(stats.flop_cbets, stats.flop_cbet_opportunities),
            turn_cbet=_rate(stats.turn_cbets, stats.turn_cbet_opportunities),
            river_cbet=_rate(stats.river_cbets, stats.river_cbet_opportunities),
            fold_to_flop_cbet=_rate(
                stats.folds_to_flop_cbet, stats.fold_to_flop_cbet_opportunities
            ),
            fold_to_turn_cbet=_rate(
                stats.folds_to_turn_cbet, stats.fold_to_turn_cbet_opportunities
            ),
            fold_to_river_cbet=_rate(
                stats.folds_to_river_cbet, stats.fold_to_river_cbet_opportunities
            ),
            postflop_aggression_factor=stats.aggression_factor(),
            postflop_aggression_frequency=stats.aggression_frequency(),
            net=stats.net,
        )
        for position, stats in sorted(position_totals.items())
        if stats.hands
    )
    return AdvancedHandAnalysis(len(materialized), players, positions)
