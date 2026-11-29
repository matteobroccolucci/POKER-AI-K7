"""Human-playable offline SNG/MTT tournament orchestration."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import random
from typing import Mapping, Sequence

from simulation.holdem import HandResult, PlayerSpec, simulate_hand
from simulation.tournament import BlindLevel
from training.human_vs_ai import HumanVsAITable, HumanVsAISnapshot


@dataclass(frozen=True)
class TournamentStanding:
    player_id: str
    stack: Decimal
    place: int
    eliminated: bool


@dataclass(frozen=True)
class TournamentTrainingSnapshot:
    tournament_format: str
    status: str
    round_number: int
    level_index: int
    stage: str
    small_blind: Decimal
    big_blind: Decimal
    ante: Decimal
    active_players: int
    table_id: str | None
    table_sizes: tuple[int, ...]
    human_table: HumanVsAISnapshot | None
    standings: tuple[TournamentStanding, ...]
    finish_order: tuple[tuple[str, int], ...]
    payouts: tuple[tuple[str, Decimal], ...]
    message: str


class TournamentTrainingSession:
    """A human seat in a full SNG/MTT with simulated parallel AI tables.

    The human plays one hand at their current table. After that hand ends,
    each other table completes one seeded AI-only hand; stacks, eliminations,
    blind levels and table balancing are then updated for the next round.
    """

    def __init__(
        self,
        players: Sequence[PlayerSpec],
        human_id: str,
        *,
        tournament_format: str = "sng",
        prize_pool: Decimal | int | float | str = "0",
        levels: Sequence[BlindLevel] | None = None,
        payout_percentages: Sequence[Decimal | int | float | str] = (1,),
        ai_difficulty: str = "intermediate",
        seed: int | None = None,
    ) -> None:
        if not isinstance(players, Sequence) or isinstance(players, (str, bytes)):
            raise TypeError("players must be a sequence of PlayerSpec objects")
        specs = tuple(players)
        if not 2 <= len(specs) <= 81:
            raise ValueError("tournament requires between 2 and 81 players")
        if any(not isinstance(player, PlayerSpec) for player in specs):
            raise TypeError("all players must be PlayerSpec objects")
        ids = [player.player_id for player in specs]
        if len(set(ids)) != len(ids):
            raise ValueError("player_id values must be unique")
        if not isinstance(human_id, str) or human_id not in ids:
            raise ValueError("human_id must match one player_id")
        if tournament_format not in {"sng", "mtt"}:
            raise ValueError("tournament_format must be sng or mtt")
        if tournament_format == "sng" and len(specs) > 9:
            raise ValueError("SNG supports at most 9 players; use MTT for larger fields")
        if ai_difficulty not in {"beginner", "intermediate", "advanced"}:
            raise ValueError("ai_difficulty must be beginner, intermediate or advanced")
        if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
            raise TypeError("seed must be an integer or None")
        pool = self._decimal("prize_pool", prize_pool)
        if pool < 0:
            raise ValueError("prize_pool must be non-negative")
        if not isinstance(payout_percentages, Sequence) or isinstance(payout_percentages, (str, bytes)) or not payout_percentages:
            raise ValueError("payout_percentages must be a non-empty sequence")
        percentages = tuple(self._decimal("payout percentage", value) for value in payout_percentages)
        if len(percentages) > len(specs):
            raise ValueError("payout positions cannot exceed the number of players")
        if any(value < 0 or value > 1 for value in percentages):
            raise ValueError("payout percentages must be between 0 and 1")
        if sum(percentages, Decimal("0")) != Decimal("1"):
            raise ValueError("payout percentages must sum exactly to 1")
        schedule = tuple(levels) if levels is not None else (
            BlindLevel("0.5", "1", hands=5),
            BlindLevel("1", "2", ante="0.25", hands=5),
            BlindLevel("2", "4", ante="0.5", hands=5),
            BlindLevel("3", "6", ante="1", hands=5),
            BlindLevel("5", "10", ante="1", hands=5),
        )
        if not schedule or any(not isinstance(level, BlindLevel) for level in schedule):
            raise ValueError("levels must contain at least one BlindLevel")
        self._specs = specs
        self.human_id = human_id
        self.tournament_format = tournament_format
        self.prize_pool = pool
        self.payout_percentages = percentages
        self.levels = schedule
        self.ai_difficulty = ai_difficulty
        self._rng = random.Random(seed)
        self._stacks = {player.player_id: player.stack for player in specs}
        self._finish_order: list[tuple[str, int]] = []
        self._payouts: tuple[tuple[str, Decimal], ...] = ()
        self._rounds_played = 0
        self._hands_played = 0
        self._table: HumanVsAITable | None = None
        self._human_group: tuple[str, ...] = ()
        self._other_groups: tuple[tuple[str, ...], ...] = ()
        self._table_sizes: tuple[int, ...] = ()
        self._status = "playing"
        self._message = "Torneo pronto: gioca la tua prima mano"
        self._start_round()

    @staticmethod
    def _decimal(name: str, value) -> Decimal:
        if isinstance(value, bool):
            raise TypeError(f"{name} must be a numeric amount")
        try:
            result = Decimal(str(value))
        except Exception:
            raise ValueError(f"{name} must be a valid decimal amount") from None
        if not result.is_finite():
            raise ValueError(f"{name} must be finite")
        return result

    @property
    def stacks(self) -> dict[str, Decimal]:
        return dict(self._stacks)

    @property
    def completed(self) -> bool:
        return sum(stack > 0 for stack in self._stacks.values()) <= 1

    @property
    def current_level_index(self) -> int:
        cumulative = 0
        for index, level in enumerate(self.levels):
            cumulative += level.hands
            if self._rounds_played < cumulative:
                return index
        return len(self.levels) - 1

    @property
    def current_level(self) -> BlindLevel:
        return self.levels[self.current_level_index]

    def _stage(self) -> str:
        active = sum(stack > 0 for stack in self._stacks.values())
        paid_places = len(self.payout_percentages)
        if active == paid_places + 1:
            return "bubble"
        if active <= 9 and len(self._specs) > 9:
            return "final_table"
        if active <= paid_places:
            return "final_table"
        if active > len(self._specs) * 0.5:
            return "early"
        return "middle"

    def _groups(self) -> tuple[tuple[str, ...], ...]:
        active = [spec.player_id for spec in self._specs if self._stacks[spec.player_id] > 0]
        if len(active) < 2:
            return ()
        table_count = (len(active) + 8) // 9
        base_size, extra = divmod(len(active), table_count)
        ordered = ([self.human_id] + [name for name in active if name != self.human_id]) if self.human_id in active else active
        groups = []
        cursor = 0
        for index in range(table_count):
            size = base_size + (1 if index < extra else 0)
            groups.append(tuple(ordered[cursor:cursor + size]))
            cursor += size
        return tuple(groups)

    def _spec_for(self, player_id: str) -> PlayerSpec:
        original = next(player for player in self._specs if player.player_id == player_id)
        return PlayerSpec(player_id, self._stacks[player_id], original.profile)

    def _icm_payouts(self) -> tuple[Decimal, ...] | None:
        if self.prize_pool <= 0 or sum(stack > 0 for stack in self._stacks.values()) > 9:
            return None
        return tuple(self.prize_pool * percent for percent in self.payout_percentages)

    def _start_round(self) -> None:
        groups = self._groups()
        if not groups:
            self._complete_tournament()
            return
        self._human_group = groups[0]
        self._other_groups = groups[1:]
        self._table_sizes = tuple(len(group) for group in groups)
        level = self.current_level
        button_index = self._rounds_played % len(self._human_group)
        button_id = self._human_group[button_index]
        self._table = HumanVsAITable(
            [self._spec_for(name) for name in self._human_group],
            self.human_id,
            small_blind=level.small_blind,
            big_blind=level.big_blind,
            ante=level.ante,
            button_id=button_id,
            seed=self._rng.randrange(0, 2**63),
            ai_difficulty=self.ai_difficulty,
            tournament_format=self.tournament_format,
            tournament_stage=self._stage(),
            icm_stacks={name: stack for name, stack in self._stacks.items() if stack > 0} if self._icm_payouts() is not None else None,
            icm_payouts=self._icm_payouts(),
        )
        self._status = "playing"
        self._message = f"Torneo {self.tournament_format.upper()} · Round {self._rounds_played + 1}"

    def _record_eliminations(self, starting_stacks: Mapping[str, Decimal]) -> None:
        busted = [
            name for name in starting_stacks
            if self._stacks[name] == 0 and not any(item[0] == name for item in self._finish_order)
        ]
        place = len(starting_stacks)
        for player_id in sorted(busted, key=lambda name: (starting_stacks[name], name)):
            self._finish_order.append((player_id, place))
            place -= 1

    def _complete_tournament(self) -> None:
        active = [name for name, stack in self._stacks.items() if stack > 0]
        if active and not any(name == active[0] for name, _ in self._finish_order):
            self._finish_order.append((active[0], 1))
        self._finish_order.sort(key=lambda item: item[1])
        payout_map = {
            player_id: (
                self.prize_pool * self.payout_percentages[place - 1]
                if place <= len(self.payout_percentages) else Decimal("0")
            )
            for player_id, place in self._finish_order
        }
        self._payouts = tuple((name, payout_map[name]) for name, _ in self._finish_order)
        self._status = "complete"
        self._table = None
        self._message = "Torneo completato"

    def _complete_round(self) -> None:
        if self._table is None:
            raise RuntimeError("no active human table")
        human_snapshot = self._table.snapshot()
        if human_snapshot.status not in {"complete", "finished"}:
            raise RuntimeError("human table hand is not complete")
        active_before = {name: stack for name, stack in self._stacks.items() if stack > 0}
        for seat in human_snapshot.seats:
            self._stacks[seat.player_id] = seat.stack
        level = self.current_level
        for table_index, group in enumerate(self._other_groups, start=1):
            table_players = [self._spec_for(name) for name in group if self._stacks[name] > 0]
            if len(table_players) < 2:
                continue
            outcome: HandResult = simulate_hand(
                table_players,
                small_blind=level.small_blind,
                big_blind=level.big_blind,
                ante=level.ante,
                dealer_index=(self._rounds_played + table_index) % len(table_players),
                seed=self._rng.randrange(0, 2**63),
                hand_id=self._hands_played + table_index + 1,
            )
            for player in outcome.players:
                self._stacks[player.player_id] = player.ending_stack
        self._hands_played += 1 + len(self._other_groups)
        self._record_eliminations(active_before)
        self._rounds_played += 1
        if self.completed:
            self._complete_tournament()
        elif self._stacks[self.human_id] <= 0:
            self._status = "eliminated"
            self._table = None
            self._message = "Sei stato eliminato. Puoi completare la simulazione per conoscere il piazzamento finale."
        else:
            self._start_round()

    def act(self, action: str, amount=None) -> TournamentTrainingSnapshot:
        if self._status != "playing" or self._table is None:
            raise RuntimeError("no active human tournament turn")
        hand = self._table.act(action, amount)
        if hand.status in {"complete", "finished"}:
            self._complete_round()
        return self.snapshot()

    def run_to_completion(self, *, max_rounds: int = 10_000) -> TournamentTrainingSnapshot:
        if isinstance(max_rounds, bool) or not isinstance(max_rounds, int):
            raise TypeError("max_rounds must be an integer")
        if max_rounds <= 0:
            raise ValueError("max_rounds must be positive")
        if self._status == "playing":
            raise RuntimeError("the human player must finish or fold the current hand first")
        if self._status == "complete":
            return self.snapshot()
        rounds = 0
        while not self.completed and rounds < max_rounds:
            active_before = {name: stack for name, stack in self._stacks.items() if stack > 0}
            groups = self._groups()
            level = self.current_level
            for table_index, group in enumerate(groups):
                players = [self._spec_for(name) for name in group if self._stacks[name] > 0]
                if len(players) < 2:
                    continue
                outcome = simulate_hand(
                    players,
                    small_blind=level.small_blind,
                    big_blind=level.big_blind,
                    ante=level.ante,
                    dealer_index=(self._rounds_played + table_index) % len(players),
                    seed=self._rng.randrange(0, 2**63),
                    hand_id=self._hands_played + table_index + 1,
                )
                for player in outcome.players:
                    self._stacks[player.player_id] = player.ending_stack
            self._record_eliminations(active_before)
            self._rounds_played += 1
            self._hands_played += len(groups)
            rounds += 1
        if not self.completed:
            raise RuntimeError("tournament did not finish within max_rounds")
        self._complete_tournament()
        return self.snapshot()

    def snapshot(self) -> TournamentTrainingSnapshot:
        active = [name for name, stack in self._stacks.items() if stack > 0]
        places = dict(self._finish_order)
        active_order = sorted(active, key=lambda name: (-self._stacks[name], name))
        standings = [
            TournamentStanding(name, self._stacks[name], index, False)
            for index, name in enumerate(active_order, start=1)
        ]
        standings.extend(
            TournamentStanding(name, self._stacks[name], place, True)
            for name, place in sorted(self._finish_order, key=lambda item: item[1])
        )
        level = self.current_level
        return TournamentTrainingSnapshot(
            tournament_format=self.tournament_format,
            status=self._status,
            round_number=self._rounds_played + (1 if self._status == "playing" else 0),
            level_index=self.current_level_index,
            stage=self._stage(),
            small_blind=level.small_blind,
            big_blind=level.big_blind,
            ante=level.ante,
            active_players=len(active),
            table_id="T1" if self._table is not None else None,
            table_sizes=self._table_sizes,
            human_table=self._table.snapshot() if self._table is not None else None,
            standings=tuple(standings),
            finish_order=tuple(sorted(self._finish_order, key=lambda item: item[1])),
            payouts=self._payouts,
            message=self._message,
        )
