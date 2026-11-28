"""Offline Texas Hold'em simulator with no-limit betting and side pots."""

from dataclasses import dataclass
from decimal import Decimal
import random
from typing import Literal, Sequence

from engine.cards import Card, Deck
from engine.hand_evaluator import evaluate_hand

Profile = Literal["tight", "balanced", "aggressive", "calling_station", "random"]
STREETS = ("preflop", "flop", "turn", "river")


@dataclass(frozen=True)
class PlayerSpec:
    player_id: str
    stack: Decimal | int | float | str
    profile: Profile = "balanced"

    def __post_init__(self) -> None:
        if not isinstance(self.player_id, str) or not self.player_id.strip():
            raise ValueError("player_id must be a non-empty string")
        if isinstance(self.stack, bool):
            raise TypeError("stack must be a positive numeric amount")
        try:
            amount = Decimal(str(self.stack))
        except Exception:
            raise ValueError("stack must be a valid decimal amount") from None
        if not amount.is_finite() or amount <= 0:
            raise ValueError("stack must be finite and positive")
        object.__setattr__(self, "stack", amount)
        if self.profile not in {"tight", "balanced", "aggressive", "calling_station", "random"}:
            raise ValueError("unsupported player profile")


@dataclass(frozen=True)
class ActionRecord:
    player_id: str
    street: str
    action: str
    amount: Decimal


@dataclass(frozen=True)
class PlayerOutcome:
    player_id: str
    hole_cards: tuple[Card, Card]
    starting_stack: Decimal
    ending_stack: Decimal
    committed: Decimal
    payout: Decimal
    net: Decimal
    folded: bool


@dataclass(frozen=True)
class HandResult:
    hand_id: int
    board: tuple[Card, ...]
    pot: Decimal
    winners: tuple[str, ...]
    players: tuple[PlayerOutcome, ...]
    actions: tuple[ActionRecord, ...]
    showdown: bool


@dataclass
class _PlayerState:
    spec: PlayerSpec
    stack: Decimal
    hole: tuple[Card, Card]
    committed: Decimal = Decimal("0")
    street_committed: Decimal = Decimal("0")
    payout: Decimal = Decimal("0")
    folded: bool = False

    @property
    def can_act(self) -> bool:
        return not self.folded and self.stack > 0


def _preflop_strength(hole: Sequence[Card]) -> float:
    first, second = sorted((card.rank for card in hole), reverse=True)
    suited = hole[0].suit == hole[1].suit
    gap = first - second
    score = 0.18 + (first - 2) / 18 + (second - 2) / 45
    if first == second:
        score += 0.28 + (first - 2) / 50
    if suited:
        score += 0.045
    if gap == 1:
        score += 0.035
    elif gap == 2:
        score += 0.015
    elif gap >= 5:
        score -= 0.04
    return max(0.05, min(0.95, score))


def _hand_strength(player: _PlayerState, board: Sequence[Card]) -> float:
    if len(board) < 3:
        return _preflop_strength(player.hole)
    rank = evaluate_hand((*player.hole, *board))
    return max(0.08, min(0.99, 0.12 + int(rank.category) * 0.085 + sum(rank.tiebreak[:2]) / 300))


def _choose_action(
    player: _PlayerState,
    board: Sequence[Card],
    to_call: Decimal,
    pot: Decimal,
    street: str,
    rng: random.Random,
    bet_available: bool,
    can_raise: bool,
    min_raise: Decimal,
) -> str:
    strength = _hand_strength(player, board)
    price = float(to_call / (pot + to_call)) if pot + to_call > 0 else 0.0
    profile = player.spec.profile

    if profile == "random":
        if to_call > 0:
            if can_raise and player.stack >= to_call + min_raise and rng.random() < 0.08:
                return "raise"
            return "call" if rng.random() < 0.58 else "fold"
        return "bet" if bet_available and rng.random() < 0.25 else "check"

    fold_threshold = {
        "tight": 0.36, "balanced": 0.25,
        "aggressive": 0.13, "calling_station": 0.07,
    }[profile]
    price_tolerance = {
        "tight": 0.85, "balanced": 1.05,
        "aggressive": 1.25, "calling_station": 1.6,
    }[profile]
    if to_call > 0:
        if strength < fold_threshold or price > strength * price_tolerance:
            return "fold"
        raise_threshold = {
            "tight": 0.91, "balanced": 0.83,
            "aggressive": 0.66, "calling_station": 0.97,
        }[profile]
        raise_frequency = {
            "tight": 0.12, "balanced": 0.22,
            "aggressive": 0.48, "calling_station": 0.04,
        }[profile]
        if (
            can_raise and player.stack >= to_call + min_raise
            and strength >= raise_threshold and rng.random() < raise_frequency
        ):
            return "raise"
        return "call"

    bet_threshold = {
        "tight": 0.78, "balanced": 0.68,
        "aggressive": 0.52, "calling_station": 0.90,
    }[profile]
    bet_frequency = {
        "tight": 0.45, "balanced": 0.60,
        "aggressive": 0.88, "calling_station": 0.20,
    }[profile]
    if bet_available and strength >= bet_threshold and rng.random() < bet_frequency:
        return "bet"
    return "check"


def _award_pots(players: list[_PlayerState], board: Sequence[Card]) -> tuple[str, ...]:
    live = [player for player in players if not player.folded]
    if len(live) == 1:
        live[0].payout += sum((p.committed for p in players), Decimal("0"))
        return (live[0].spec.player_id,)

    levels = sorted({player.committed for player in players if player.committed > 0})
    previous = Decimal("0")
    winners_all: list[str] = []
    for level in levels:
        contributors = [player for player in players if player.committed >= level]
        side_pot = (level - previous) * len(contributors)
        eligible = [player for player in contributors if not player.folded]
        previous = level
        if not eligible or side_pot <= 0:
            continue
        scores = {
            player.spec.player_id: evaluate_hand((*player.hole, *board)).score
            for player in eligible
        }
        best = max(scores.values())
        winners = [player for player in eligible if scores[player.spec.player_id] == best]
        share = side_pot / Decimal(len(winners))
        remainder = side_pot - share * len(winners)
        for index, winner in enumerate(winners):
            winner.payout += share + (remainder if index == 0 else Decimal("0"))
            if winner.spec.player_id not in winners_all:
                winners_all.append(winner.spec.player_id)
    return tuple(winners_all)


def simulate_hand(
    players: Sequence[PlayerSpec],
    *,
    small_blind: Decimal | int | float | str = "0.5",
    big_blind: Decimal | int | float | str = "1",
    dealer_index: int = 0,
    seed: int | None = None,
    hand_id: int = 1,
    ante: Decimal | int | float | str = "0",
) -> HandResult:
    """Simulate a single hand with profile-driven agents, offline only.

    Supports no-limit bets/raises, short all-in raises, reopening rules,
    side-pot layers, split pots and optional per-player antes. Rake and
    live-site integration are not modeled. This is an offline simulator.
    """
    if not isinstance(players, Sequence) or isinstance(players, (str, bytes)):
        raise TypeError("players must be a sequence of PlayerSpec objects")
    specs = tuple(players)
    if len(specs) < 2 or len(specs) > 9:
        raise ValueError("a table must contain between 2 and 9 players")
    if any(not isinstance(player, PlayerSpec) for player in specs):
        raise TypeError("all players must be PlayerSpec objects")
    ids = [player.player_id for player in specs]
    if len(ids) != len(set(ids)):
        raise ValueError("player_id values must be unique")
    if isinstance(dealer_index, bool) or not isinstance(dealer_index, int):
        raise TypeError("dealer_index must be an integer")
    if not 0 <= dealer_index < len(specs):
        raise ValueError("dealer_index is outside the table")
    if isinstance(hand_id, bool) or not isinstance(hand_id, int) or hand_id < 0:
        raise ValueError("hand_id must be a non-negative integer")
    if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
        raise TypeError("seed must be an integer or None")

    try:
        sb, bb = Decimal(str(small_blind)), Decimal(str(big_blind))
    except Exception:
        raise ValueError("blind amounts must be valid decimals") from None
    try:
        ante_amount = Decimal(str(ante))
    except Exception:
        raise ValueError("ante must be a valid decimal amount") from None
    if not ante_amount.is_finite() or ante_amount < 0:
        raise ValueError("ante must be finite and non-negative")
    if not sb.is_finite() or not bb.is_finite() or sb <= 0 or bb <= 0 or sb > bb:
        raise ValueError("blinds must be finite, positive and small_blind <= big_blind")

    rng = random.Random(seed)
    deck = Deck(seed)
    deck.shuffle()
    hole_cards = [tuple(deck.draw(2)) for _ in specs]
    states = [
        _PlayerState(spec, spec.stack, hole_cards[index])
        for index, spec in enumerate(specs)
    ]
    actions: list[ActionRecord] = []
    board: list[Card] = []

    def post_ante(index: int, amount: Decimal) -> None:
        player = states[index]
        paid = min(player.stack, amount)
        player.stack -= paid
        player.committed += paid
        actions.append(ActionRecord(player.spec.player_id, "preflop", "ante", paid))

    for index in range(len(states)):
        if ante_amount:
            post_ante(index, ante_amount)

    def post_blind(index: int, amount: Decimal, label: str) -> None:
        player = states[index]
        paid = min(player.stack, amount)
        player.stack -= paid
        player.committed += paid
        player.street_committed += paid
        actions.append(ActionRecord(player.spec.player_id, "preflop", label, paid))

    if len(states) == 2:
        small_index, big_index = dealer_index, (dealer_index + 1) % len(states)
    else:
        small_index = (dealer_index + 1) % len(states)
        big_index = (dealer_index + 2) % len(states)
    post_blind(small_index, sb, "small_blind")
    post_blind(big_index, bb, "big_blind")

    def betting_round(street: str, first_index: int, current_bet: Decimal) -> None:
        min_raise = bb
        pending = [
            (first_index + offset) % len(states)
            for offset in range(len(states))
            if states[(first_index + offset) % len(states)].can_act
        ]
        acted_since_full_raise: set[int] = set()

        while pending:
            index = pending.pop(0)
            player = states[index]
            if not player.can_act:
                continue
            to_call = max(Decimal("0"), current_bet - player.street_committed)
            pot = sum((item.committed for item in states), Decimal("0"))
            bet_available = current_bet == 0 and any(
                other_index != index and other.can_act
                for other_index, other in enumerate(states)
            )
            can_raise = (
                index not in acted_since_full_raise
                and player.stack > to_call
                and any(
                    other_index != index and other.can_act
                    for other_index, other in enumerate(states)
                )
            )
            action = _choose_action(
                player, board, to_call, pot, street, rng,
                bet_available, can_raise, min_raise,
            )
            paid = Decimal("0")

            if action == "fold":
                player.folded = True
            elif action == "check":
                pass
            elif action == "call":
                paid = min(player.stack, to_call)
            elif action in {"bet", "raise"}:
                if action == "bet":
                    desired = max(bb, pot * Decimal("0.5"))
                    paid = min(player.stack, desired)
                    new_bet = player.street_committed + paid
                    raise_size = new_bet - current_bet
                else:
                    desired_raise = max(min_raise, pot * Decimal("0.5"))
                    paid = min(player.stack, to_call + desired_raise)
                    new_bet = player.street_committed + paid
                    raise_size = new_bet - current_bet

                if paid <= to_call and action == "raise":
                    action = "call"
                    paid = min(player.stack, to_call)
                else:
                    current_bet = new_bet
                    full_raise = raise_size >= min_raise
                    if full_raise:
                        min_raise = raise_size
                        acted_since_full_raise = {index}
                    else:
                        acted_since_full_raise.add(index)
                    pending = [
                        (index + offset) % len(states)
                        for offset in range(1, len(states))
                        if states[(index + offset) % len(states)].can_act
                        and states[(index + offset) % len(states)].street_committed < current_bet
                    ]

            player.stack -= paid
            player.committed += paid
            player.street_committed += paid
            actions.append(ActionRecord(player.spec.player_id, street, action, paid))
            acted_since_full_raise.add(index)

            if sum(not item.folded for item in states) <= 1:
                return

    preflop_first = (big_index + 1) % len(states)
    betting_round("preflop", preflop_first, max(states[small_index].street_committed, states[big_index].street_committed))

    showdown = sum(not item.folded for item in states) > 1
    if showdown:
        for street, count, first in (
            ("flop", 3, (dealer_index + 1) % len(states)),
            ("turn", 1, (dealer_index + 1) % len(states)),
            ("river", 1, (dealer_index + 1) % len(states)),
        ):
            board.extend(deck.draw(count))
            for player in states:
                player.street_committed = Decimal("0")
            betting_round(street, first, Decimal("0"))
            if sum(not item.folded for item in states) <= 1:
                showdown = False
                break

    if showdown:
        winners = _award_pots(states, board)
    else:
        winners = _award_pots(states, board)

    pot = sum((player.committed for player in states), Decimal("0"))
    outcomes = tuple(
        PlayerOutcome(
            player_id=player.spec.player_id,
            hole_cards=player.hole,
            starting_stack=player.spec.stack,
            ending_stack=player.stack + player.payout,
            committed=player.committed,
            payout=player.payout,
            net=player.payout - player.committed,
            folded=player.folded,
        )
        for player in states
    )
    return HandResult(
        hand_id=hand_id,
        board=tuple(board),
        pot=pot,
        winners=winners,
        players=outcomes,
        actions=tuple(actions),
        showdown=showdown,
    )


class TableSimulator:
    """Run reproducible sequences of independent hands with persistent stacks."""

    def __init__(
        self,
        players: Sequence[PlayerSpec],
        *,
        small_blind: Decimal | int | float | str = "0.5",
        big_blind: Decimal | int | float | str = "1",
        seed: int | None = None,
    ) -> None:
        self._specs = tuple(players)
        if not self._specs or any(not isinstance(player, PlayerSpec) for player in self._specs):
            raise TypeError("players must contain PlayerSpec objects")
        self.small_blind = small_blind
        self.big_blind = big_blind
        self._rng = random.Random(seed)
        self._hand_number = 0
        self._stacks = {player.player_id: player.stack for player in self._specs}

    @property
    def stacks(self) -> dict[str, Decimal]:
        return dict(self._stacks)

    def play_hand(self, dealer_index: int | None = None) -> HandResult:
        active = [
            PlayerSpec(spec.player_id, stack, spec.profile)
            for spec in self._specs
            if (stack := self._stacks[spec.player_id]) > 0
        ]
        if len(active) < 2:
            raise ValueError("at least two players with chips are required")
        if dealer_index is None:
            dealer_index = self._hand_number % len(active)
        result = simulate_hand(
            active,
            small_blind=self.small_blind,
            big_blind=self.big_blind,
            dealer_index=dealer_index % len(active),
            seed=self._rng.randrange(0, 2**63),
            hand_id=self._hand_number + 1,
        )
        for outcome in result.players:
            self._stacks[outcome.player_id] = outcome.ending_stack
        self._hand_number += 1
        return result

    def play(self, hands: int) -> tuple[HandResult, ...]:
        if isinstance(hands, bool) or not isinstance(hands, int):
            raise TypeError("hands must be an integer")
        if hands < 0:
            raise ValueError("hands must be non-negative")
        results = []
        for _ in range(hands):
            if sum(stack > 0 for stack in self._stacks.values()) < 2:
                break
            results.append(self.play_hand())
        return tuple(results)
