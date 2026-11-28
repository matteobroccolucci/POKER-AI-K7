"""Offline tournament orchestration and Independent Chip Model calculations."""

from dataclasses import dataclass
from decimal import Decimal
import random
from typing import Mapping, Sequence

from simulation.holdem import HandResult, PlayerSpec, simulate_hand


def _decimal(value: Decimal | int | float | str, name: str) -> Decimal:
    if isinstance(value, bool):
        raise TypeError(f"{name} must be a numeric amount")
    try:
        result = Decimal(str(value))
    except Exception:
        raise ValueError(f"{name} must be a valid decimal amount") from None
    if not result.is_finite():
        raise ValueError(f"{name} must be finite")
    return result


@dataclass(frozen=True)
class BlindLevel:
    small_blind: Decimal | int | float | str
    big_blind: Decimal | int | float | str
    ante: Decimal | int | float | str = "0"
    hands: int = 10

    def __post_init__(self) -> None:
        small = _decimal(self.small_blind, "small_blind")
        big = _decimal(self.big_blind, "big_blind")
        ante = _decimal(self.ante, "ante")
        if small <= 0 or big <= 0 or small > big:
            raise ValueError("blinds must be positive and small_blind <= big_blind")
        if ante < 0:
            raise ValueError("ante must be non-negative")
        if isinstance(self.hands, bool) or not isinstance(self.hands, int):
            raise TypeError("hands must be an integer")
        if self.hands <= 0:
            raise ValueError("hands per level must be positive")
        object.__setattr__(self, "small_blind", small)
        object.__setattr__(self, "big_blind", big)
        object.__setattr__(self, "ante", ante)


@dataclass(frozen=True)
class ICMResult:
    expected_payouts: tuple[tuple[str, Decimal], ...]

    def as_dict(self) -> dict[str, Decimal]:
        return dict(self.expected_payouts)


def calculate_icm(
    stacks: Mapping[str, Decimal | int | float | str],
    payouts: Sequence[Decimal | int | float | str],
) -> ICMResult:
    """Calculate exact ICM expected payouts using subset dynamic programming.

    The first payout is for 1st place, the second for 2nd, etc. Exact
    calculation is limited to 18 remaining players to bound memory and time.
    """
    if not isinstance(stacks, Mapping) or not stacks:
        raise ValueError("stacks must be a non-empty player-to-stack mapping")
    if len(stacks) > 18:
        raise ValueError("exact ICM supports at most 18 players")
    names = tuple(stacks)
    if any(not isinstance(name, str) or not name.strip() for name in names):
        raise ValueError("player names must be non-empty strings")
    amounts = tuple(_decimal(stacks[name], f"stack[{name}]") for name in names)
    if any(amount <= 0 for amount in amounts):
        raise ValueError("all ICM stacks must be positive")
    if not isinstance(payouts, Sequence) or isinstance(payouts, (str, bytes)) or not payouts:
        raise ValueError("payouts must be a non-empty sequence")
    prize_values = tuple(_decimal(value, "payout") for value in payouts)
    if len(prize_values) > len(names):
        raise ValueError("payout positions cannot exceed the number of players")
    if any(value < 0 for value in prize_values):
        raise ValueError("payouts must be non-negative")

    count = len(names)
    full_mask = (1 << count) - 1
    total_stack = sum(amounts, Decimal("0"))
    probabilities = [Decimal("0")] * (1 << count)
    probabilities[0] = Decimal("1")
    expected = [Decimal("0")] * count

    for mask in range(1 << count):
        probability = probabilities[mask]
        if probability == 0 or mask == full_mask:
            continue
        place = mask.bit_count()
        remaining = total_stack - sum(
            (amounts[index] for index in range(count) if mask & (1 << index)),
            Decimal("0"),
        )
        for index, stack in enumerate(amounts):
            bit = 1 << index
            if mask & bit:
                continue
            next_probability = probability * stack / remaining
            if place < len(prize_values):
                expected[index] += next_probability * prize_values[place]
            probabilities[mask | bit] += next_probability

    return ICMResult(tuple((names[index], expected[index]) for index in range(count)))


@dataclass(frozen=True)
class TournamentResult:
    hands_played: int
    rounds_played: int
    finish_order: tuple[tuple[str, int], ...]
    final_stacks: tuple[tuple[str, Decimal], ...]
    payouts: tuple[tuple[str, Decimal], ...]
    hands: tuple[HandResult, ...]

    def payout_map(self) -> dict[str, Decimal]:
        return dict(self.payouts)


class Tournament:
    """Offline single- or multi-table no-limit tournament for up to 81 agents."""

    def __init__(
        self,
        players: Sequence[PlayerSpec],
        *,
        prize_pool: Decimal | int | float | str,
        levels: Sequence[BlindLevel],
        payout_percentages: Sequence[Decimal | int | float | str] = (1,),
        seed: int | None = None,
    ) -> None:
        if not isinstance(players, Sequence) or isinstance(players, (str, bytes)):
            raise TypeError("players must be a sequence of PlayerSpec objects")
        specs = tuple(players)
        if not 2 <= len(specs) <= 81:
            raise ValueError("a tournament requires between 2 and 81 players")
        if any(not isinstance(player, PlayerSpec) for player in specs):
            raise TypeError("all players must be PlayerSpec objects")
        ids = [player.player_id for player in specs]
        if len(ids) != len(set(ids)):
            raise ValueError("player_id values must be unique")
        if not isinstance(levels, Sequence) or not levels:
            raise ValueError("at least one blind level is required")
        if any(not isinstance(level, BlindLevel) for level in levels):
            raise TypeError("levels must contain BlindLevel objects")
        pool = _decimal(prize_pool, "prize_pool")
        if pool < 0:
            raise ValueError("prize_pool must be non-negative")
        if not isinstance(payout_percentages, Sequence) or isinstance(
            payout_percentages, (str, bytes)
        ) or not payout_percentages:
            raise ValueError("payout_percentages must be a non-empty sequence")
        percentages = tuple(
            _decimal(value, "payout percentage") for value in payout_percentages
        )
        if len(percentages) > len(specs):
            raise ValueError("payout positions cannot exceed the number of entrants")
        if any(value < 0 or value > 1 for value in percentages):
            raise ValueError("payout percentages must be between 0 and 1")
        if sum(percentages, Decimal("0")) != Decimal("1"):
            raise ValueError("payout percentages must sum exactly to 1")
        if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
            raise TypeError("seed must be an integer or None")

        self._players = specs
        self._stacks = {player.player_id: player.stack for player in specs}
        self.prize_pool = pool
        self.levels = tuple(levels)
        self.payout_percentages = percentages
        self._rng = random.Random(seed)
        self._hands: list[HandResult] = []
        self._finish_order: list[tuple[str, int]] = []
        self._rounds_played = 0

    @property
    def stacks(self) -> dict[str, Decimal]:
        return dict(self._stacks)

    @property
    def completed(self) -> bool:
        return sum(stack > 0 for stack in self._stacks.values()) <= 1

    @property
    def current_level_index(self) -> int:
        hand_number = self._rounds_played
        cumulative = 0
        for index, level in enumerate(self.levels):
            cumulative += level.hands
            if hand_number < cumulative:
                return index
        return len(self.levels) - 1

    @property
    def current_level(self) -> BlindLevel:
        return self.levels[self.current_level_index]

    def play_round(self) -> tuple[HandResult, ...]:
        """Play one hand at every active table, then rebalance next round.

        Fields are split as evenly as possible into tables of 2–9 players.
        Eliminations from all tables in the same round are ranked by their
        pre-round stack when more than one player busts simultaneously.
        """
        if self.completed:
            raise ValueError("tournament is already complete")
        active_ids = [name for name, stack in self._stacks.items() if stack > 0]
        starting_stacks = {name: self._stacks[name] for name in active_ids}
        active_specs = [
            next(spec for spec in self._players if spec.player_id == name)
            for name in active_ids
        ]

        table_count = (len(active_specs) + 8) // 9
        base_size, extra = divmod(len(active_specs), table_count)
        results: list[HandResult] = []
        cursor = 0
        level = self.current_level
        for table_index in range(table_count):
            table_size = base_size + (1 if table_index < extra else 0)
            table_specs = active_specs[cursor:cursor + table_size]
            cursor += table_size
            result = simulate_hand(
                [
                    PlayerSpec(spec.player_id, self._stacks[spec.player_id], spec.profile)
                    for spec in table_specs
                ],
                small_blind=level.small_blind,
                big_blind=level.big_blind,
                ante=level.ante,
                dealer_index=(self._rounds_played + table_index) % table_size,
                seed=self._rng.randrange(0, 2**63),
                hand_id=len(self._hands) + len(results) + 1,
            )
            for outcome in result.players:
                self._stacks[outcome.player_id] = outcome.ending_stack
            results.append(result)

        busted = [name for name in active_ids if self._stacks[name] == 0]
        place = len(active_ids)
        for player_id in sorted(busted, key=lambda name: starting_stacks[name]):
            self._finish_order.append((player_id, place))
            place -= 1

        self._hands.extend(results)
        self._rounds_played += 1
        return tuple(results)

    def play_hand(self) -> HandResult:
        """Play one hand when the tournament currently fits on a single table."""
        active_count = sum(stack > 0 for stack in self._stacks.values())
        if active_count > 9:
            raise ValueError("multi-table tournaments must use play_round")
        return self.play_round()[0]

    def run(self, *, max_hands: int = 10_000) -> TournamentResult:
        if isinstance(max_hands, bool) or not isinstance(max_hands, int):
            raise TypeError("max_hands must be an integer")
        if max_hands <= 0:
            raise ValueError("max_hands must be positive")
        while not self.completed and self._rounds_played < max_hands:
            self.play_round()
        if not self.completed:
            raise RuntimeError("tournament did not finish within max_hands rounds")

        winner = next(name for name, stack in self._stacks.items() if stack > 0)
        if not any(player_id == winner and place == 1 for player_id, place in self._finish_order):
            self._finish_order.append((winner, 1))
        ordered = tuple(sorted(self._finish_order, key=lambda item: item[1]))
        payout_map = {
            player_id: (
                self.prize_pool * self.payout_percentages[place - 1]
                if place <= len(self.payout_percentages)
                else Decimal("0")
            )
            for player_id, place in ordered
        }
        return TournamentResult(
            hands_played=len(self._hands),
            rounds_played=self._rounds_played,
            finish_order=ordered,
            final_stacks=tuple(self._stacks.items()),
            payouts=tuple((name, payout_map[name]) for name, _ in ordered),
            hands=tuple(self._hands),
        )
