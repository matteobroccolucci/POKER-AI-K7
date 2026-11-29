"""Turn-based human-versus-AI Texas Hold'em training, offline only."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import random
from typing import Literal, Mapping, Sequence

from engine.cards import Card, Deck
from engine.hand_evaluator import evaluate_hand
from simulation.holdem import Profile, PlayerSpec
from training.ai_strategy import StrategyDecision, choose_ai_action

Action = Literal["fold", "check", "call", "bet", "raise", "all_in"]
STREETS = ("preflop", "flop", "turn", "river")


@dataclass(frozen=True)
class HumanSeatView:
    player_id: str
    profile: str
    stack: Decimal
    starting_stack: Decimal
    committed: Decimal
    street_committed: Decimal
    is_human: bool
    folded: bool
    all_in: bool
    hole_cards: tuple[Card, Card] | None


@dataclass(frozen=True)
class HumanActionRecord:
    player_id: str
    street: str
    action: str
    amount: Decimal


@dataclass(frozen=True)
class HumanHandSummary:
    hand_id: int
    board: tuple[Card, ...]
    pot: Decimal
    winners: tuple[str, ...]
    net_by_player: tuple[tuple[str, Decimal], ...]
    showdown: bool


@dataclass(frozen=True)
class HumanVsAISnapshot:
    hand_id: int
    street: str
    board: tuple[Card, ...]
    pot: Decimal
    current_bet: Decimal
    current_actor: str | None
    human_id: str
    to_call: Decimal
    min_raise_to: Decimal | None
    max_raise_to: Decimal
    legal_actions: tuple[str, ...]
    seats: tuple[HumanSeatView, ...]
    actions: tuple[HumanActionRecord, ...]
    status: str
    message: str
    last_hand: HumanHandSummary | None
    ai_decisions: tuple[StrategyDecision, ...] = ()


@dataclass
class _Seat:
    spec: PlayerSpec
    stack: Decimal
    starting_stack: Decimal
    hole: tuple[Card, Card] = ()
    committed: Decimal = Decimal("0")
    street_committed: Decimal = Decimal("0")
    folded: bool = False
    payout: Decimal = Decimal("0")

    @property
    def active(self) -> bool:
        return not self.folded and self.stack > 0


def _preflop_strength(cards: tuple[Card, Card]) -> float:
    high, low = sorted((card.rank for card in cards), reverse=True)
    gap = high - low
    score = 0.18 + (high - 2) / 18 + (low - 2) / 45
    if high == low:
        score += 0.28 + (high - 2) / 50
    if cards[0].suit == cards[1].suit:
        score += 0.045
    if gap == 1:
        score += 0.035
    elif gap == 2:
        score += 0.015
    elif gap >= 5:
        score -= 0.04
    return max(0.05, min(0.95, score))


def _strength(seat: _Seat, board: Sequence[Card]) -> float:
    if len(board) < 3:
        return _preflop_strength(seat.hole)
    rank = evaluate_hand((*seat.hole, *board))
    return max(0.08, min(0.99, 0.12 + int(rank.category) * 0.085 + sum(rank.tiebreak[:2]) / 300))


class HumanVsAITable:
    """A manual human seat against deterministic profile-driven AI opponents.

    Bet and raise amounts are expressed as the total contribution on the
    current street (raise-to), not as the additional amount to put in.
    """

    def __init__(
        self,
        players: Sequence[PlayerSpec],
        human_id: str,
        *,
        small_blind: Decimal | int | float | str = "0.5",
        big_blind: Decimal | int | float | str = "1",
        seed: int | None = None,
        ai_difficulty: str = "intermediate",
        tournament_format: str = "sng",
        tournament_stage: str = "middle",
        ante: Decimal | int | float | str = "0",
        button_id: str | None = None,
        icm_stacks: Mapping[str, Decimal | int | float | str] | None = None,
        icm_payouts: Sequence[Decimal | int | float | str] | None = None,
    ) -> None:
        if not isinstance(players, Sequence) or isinstance(players, (str, bytes)):
            raise TypeError("players must be a sequence of PlayerSpec objects")
        specs = tuple(players)
        if not 2 <= len(specs) <= 9:
            raise ValueError("table requires between 2 and 9 players")
        if any(not isinstance(player, PlayerSpec) for player in specs):
            raise TypeError("all players must be PlayerSpec objects")
        ids = [player.player_id for player in specs]
        if len(set(ids)) != len(ids):
            raise ValueError("player_id values must be unique")
        if not isinstance(human_id, str) or human_id not in ids:
            raise ValueError("human_id must match one player_id")
        if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
            raise TypeError("seed must be an integer or None")
        self._sb = self._amount("small_blind", small_blind, positive=True)
        self._bb = self._amount("big_blind", big_blind, positive=True)
        self._ante = self._amount("ante", ante)
        if self._sb > self._bb:
            raise ValueError("small_blind cannot exceed big_blind")
        if ai_difficulty not in {"beginner", "intermediate", "advanced"}:
            raise ValueError("ai_difficulty must be beginner, intermediate or advanced")
        if tournament_format not in {"cash", "sng", "mtt"}:
            raise ValueError("tournament_format must be cash, sng or mtt")
        if tournament_stage not in {"early", "middle", "bubble", "final_table"}:
            raise ValueError("tournament_stage must be early, middle, bubble or final_table")
        self.ai_difficulty = ai_difficulty
        self.tournament_format = tournament_format
        self.tournament_stage = tournament_stage
        if button_id is not None and button_id not in ids:
            raise ValueError("button_id must match one player_id at this table")
        if icm_stacks is not None and (not isinstance(icm_stacks, Mapping) or human_id not in icm_stacks):
            raise ValueError("icm_stacks must be a mapping containing the human_id")
        if icm_payouts is not None and (not isinstance(icm_payouts, Sequence) or isinstance(icm_payouts, (str, bytes)) or not icm_payouts):
            raise ValueError("icm_payouts must be a non-empty sequence")
        self._icm_stacks = dict(icm_stacks) if icm_stacks is not None else None
        self._icm_payouts = tuple(icm_payouts) if icm_payouts is not None else None
        self._specs = specs
        self.human_id = human_id
        self._seed = seed
        self._rng = random.Random(seed)
        self._stacks = {item.player_id: item.stack for item in specs}
        self._dealer_index = (ids.index(button_id) - 1) if button_id is not None else -1
        self._hand_id = 0
        self._seats: list[_Seat] = []
        self._board: list[Card] = []
        self._actions: list[HumanActionRecord] = []
        self._pending: list[str] = []
        self._acted_since_full_raise: set[str] = set()
        self._current_bet = Decimal("0")
        self._last_raise = self._bb
        self._street = "preflop"
        self._pot = Decimal("0")
        self._status = "ready"
        self._message = "Tavolo pronto"
        self._last_hand: HumanHandSummary | None = None
        self._deck: Deck | None = None
        self._ai_decisions: list[StrategyDecision] = []
        self._history: dict[str, dict[str, dict[str, int]]] = {
            player_id: {} for player_id in ids
        }
        self._start_hand()

    @staticmethod
    def _amount(name: str, value, *, positive: bool = False) -> Decimal:
        if isinstance(value, bool):
            raise TypeError(f"{name} must be a decimal amount")
        try:
            amount = Decimal(str(value))
        except (InvalidOperation, ValueError):
            raise ValueError(f"{name} must be a valid decimal amount") from None
        if not amount.is_finite() or amount < 0 or (positive and amount == 0):
            raise ValueError(f"{name} must be finite and {'positive' if positive else 'non-negative'}")
        return amount

    def _start_hand(self) -> None:
        active_specs = [spec for spec in self._specs if self._stacks[spec.player_id] > 0]
        if len(active_specs) < 2 or self._stacks[self.human_id] <= 0:
            self._status = "finished"
            self._message = "Partita terminata: il giocatore umano è eliminato o restano meno di due giocatori"
            self._pending = []
            return
        self._hand_id += 1
        self._dealer_index = (self._dealer_index + 1) % len(self._specs)
        while self._stacks[self._specs[self._dealer_index].player_id] <= 0:
            self._dealer_index = (self._dealer_index + 1) % len(self._specs)
        self._seats = [
            _Seat(spec, self._stacks[spec.player_id], self._stacks[spec.player_id])
            for spec in active_specs
        ]
        self._board = []
        self._actions = []
        self._pending = []
        self._acted_since_full_raise = set()
        self._current_bet = Decimal("0")
        self._last_raise = self._bb
        self._street = "preflop"
        self._pot = Decimal("0")
        self._last_hand = None
        self._deck = Deck(self._rng.randrange(0, 2**63))
        self._deck.shuffle()
        for seat in self._seats:
            seat.hole = tuple(self._deck.draw(2))
        if self._ante > 0:
            for seat in self._seats:
                self._post_ante(seat)
        button_id = self._specs[self._dealer_index].player_id
        button = next(i for i, seat in enumerate(self._seats) if seat.spec.player_id == button_id)
        if len(self._seats) == 2:
            sb_index, bb_index = button, (button + 1) % len(self._seats)
        else:
            sb_index, bb_index = (button + 1) % len(self._seats), (button + 2) % len(self._seats)
        self._post_blind(sb_index, self._sb, "small_blind")
        self._post_blind(bb_index, self._bb, "big_blind")
        self._current_bet = max(seat.street_committed for seat in self._seats)
        self._pending = self._order_after(bb_index, require_call=False)
        self._status = "playing"
        self._message = "La tua mano: scegli un'azione"
        self._continue_until_human()

    def _seat(self, player_id: str) -> _Seat:
        return next(seat for seat in self._seats if seat.spec.player_id == player_id)

    def _post_ante(self, seat: _Seat) -> None:
        paid = min(seat.stack, self._ante)
        seat.stack -= paid
        seat.committed += paid
        self._pot += paid
        self._actions.append(HumanActionRecord(seat.spec.player_id, "preflop", "ante", paid))

    def _post_blind(self, index: int, amount: Decimal, label: str) -> None:
        seat = self._seats[index]
        paid = min(seat.stack, amount)
        seat.stack -= paid
        seat.committed += paid
        seat.street_committed += paid
        self._pot += paid
        self._actions.append(HumanActionRecord(seat.spec.player_id, "preflop", label, paid))

    def _order_after(self, index: int, *, require_call: bool) -> list[str]:
        result = []
        for offset in range(1, len(self._seats) + 1):
            seat = self._seats[(index + offset) % len(self._seats)]
            if seat.active and (not require_call or seat.street_committed < self._current_bet):
                result.append(seat.spec.player_id)
        return result

    def _to_call(self, seat: _Seat) -> Decimal:
        return max(Decimal("0"), self._current_bet - seat.street_committed)

    def _max_raise_to(self, seat: _Seat) -> Decimal:
        return seat.street_committed + seat.stack

    def _can_raise(self, seat: _Seat) -> bool:
        return (
            seat.spec.player_id not in self._acted_since_full_raise
            and seat.stack > self._to_call(seat)
            and sum(1 for other in self._seats if other.spec.player_id != seat.spec.player_id and other.active) > 0
        )

    def _legal_actions(self, seat: _Seat) -> tuple[str, ...]:
        if not seat.active or self._status != "playing":
            return ()
        to_call = self._to_call(seat)
        actions = ["fold"]
        if to_call == 0:
            actions.append("check")
        else:
            actions.append("call")
        if self._can_raise(seat) and self._max_raise_to(seat) > self._current_bet:
            actions.append("raise" if self._current_bet else "bet")
        if seat.stack > 0 and (
            self._max_raise_to(seat) <= self._current_bet
            or self._can_raise(seat)
            or seat.stack <= to_call
        ):
            actions.append("all_in")
        return tuple(actions)

    def _snapshot(self) -> HumanVsAISnapshot:
        actor = self._pending[0] if self._pending else None
        human_turn = actor == self.human_id and self._status == "playing"
        human = self._seat(self.human_id) if any(s.spec.player_id == self.human_id for s in self._seats) else None
        to_call = self._to_call(human) if human and human_turn else Decimal("0")
        min_raise_to = (
            self._current_bet + self._last_raise
            if human and human_turn and self._can_raise(human) else None
        )
        max_raise_to = self._max_raise_to(human) if human and human_turn else Decimal("0")
        views = []
        for seat in self._seats:
            reveal = seat.spec.player_id == self.human_id or (
                self._status == "complete"
                and self._last_hand is not None
                and self._last_hand.showdown
                and not self._seat(self.human_id).folded
                and not seat.folded
            )
            views.append(HumanSeatView(
                player_id=seat.spec.player_id,
                profile=seat.spec.profile,
                stack=seat.stack,
                starting_stack=seat.starting_stack,
                committed=seat.committed,
                street_committed=seat.street_committed,
                is_human=seat.spec.player_id == self.human_id,
                folded=seat.folded,
                all_in=seat.stack == 0 and not seat.folded,
                hole_cards=seat.hole if reveal else None,
            ))
        return HumanVsAISnapshot(
            hand_id=self._hand_id,
            street=self._street,
            board=tuple(self._board),
            pot=self._pot,
            current_bet=self._current_bet,
            current_actor=actor,
            human_id=self.human_id,
            to_call=to_call,
            min_raise_to=min_raise_to,
            max_raise_to=max_raise_to,
            legal_actions=self._legal_actions(human) if human_turn and human else (),
            seats=tuple(views),
            actions=tuple(self._actions),
            status=self._status,
            message=self._message,
            last_hand=self._last_hand,
            ai_decisions=tuple(self._ai_decisions[-50:]),
        )

    def snapshot(self) -> HumanVsAISnapshot:
        """Return a read-only view; opponent hole cards are masked until showdown."""
        return self._snapshot()

    def act(self, action: Action | str, amount: Decimal | int | float | str | None = None) -> HumanVsAISnapshot:
        """Apply the human action and automatically run AI turns until next human turn."""
        if self._status != "playing":
            raise RuntimeError("no active hand; call next_hand() to start another")
        if not self._pending or self._pending[0] != self.human_id:
            raise RuntimeError("it is not the human player's turn")
        seat = self._seat(self.human_id)
        self._apply_action(seat, action, amount)
        self._continue_until_human()
        return self.snapshot()

    def next_hand(self) -> HumanVsAISnapshot:
        if self._status != "complete":
            raise RuntimeError("current hand must be completed before starting the next one")
        self._start_hand()
        return self.snapshot()

    def _apply_action(self, seat: _Seat, action: str, amount=None) -> None:
        if action not in {"fold", "check", "call", "bet", "raise", "all_in"}:
            raise ValueError("unsupported action")
        legal = self._legal_actions(seat)
        if action not in legal:
            raise ValueError(f"action '{action}' is not legal; available: {', '.join(legal)}")
        to_call = self._to_call(seat)
        paid = Decimal("0")
        recorded_action = action
        if action == "fold":
            seat.folded = True
        elif action == "check":
            pass
        elif action == "call":
            paid = min(seat.stack, to_call)
        else:
            if action == "all_in":
                target = self._max_raise_to(seat)
            else:
                if amount is None:
                    raise ValueError("bet/raise requires a raise-to amount")
                target = self._amount("amount", amount, positive=True)
            if target > self._max_raise_to(seat):
                raise ValueError("raise-to amount exceeds available stack")
            if target <= self._current_bet:
                if action != "all_in" or target != self._max_raise_to(seat):
                    raise ValueError("bet/raise amount must exceed current bet")
                paid = min(seat.stack, to_call)
                recorded_action = "call"
            else:
                raise_size = target - self._current_bet
                is_all_in = target == self._max_raise_to(seat)
                minimum = self._bb if self._current_bet == 0 else self._last_raise
                if raise_size < minimum and not is_all_in:
                    raise ValueError(f"minimum raise-to is {self._current_bet + minimum}")
                if action == "bet" and self._current_bet != 0:
                    raise ValueError("bet is only legal when no bet is outstanding")
                if action == "raise" and self._current_bet == 0:
                    raise ValueError("use bet when no bet is outstanding")
                if action == "all_in" and not self._can_raise(seat) and target > self._current_bet:
                    raise ValueError("raising is not reopened for this player")
                paid = target - seat.street_committed
                full_raise = raise_size >= minimum
                self._current_bet = target
                if full_raise:
                    self._last_raise = raise_size
                    self._acted_since_full_raise = {seat.spec.player_id}
                else:
                    self._acted_since_full_raise.add(seat.spec.player_id)
                self._pending = self._order_after(
                    self._seats.index(seat), require_call=True
                )
        seat.stack -= paid
        seat.street_committed += paid
        seat.committed += paid
        self._pot += paid
        self._actions.append(HumanActionRecord(
            seat.spec.player_id, self._street, recorded_action, paid
        ))
        street_counts = self._history.setdefault(seat.spec.player_id, {}).setdefault(self._street, {})
        street_counts[recorded_action] = street_counts.get(recorded_action, 0) + 1
        self._acted_since_full_raise.add(seat.spec.player_id)
        if self._pending and self._pending[0] == seat.spec.player_id:
            self._pending.pop(0)
        if len([item for item in self._seats if not item.folded]) <= 1:
            self._finish_hand(showdown=False)
        elif not self._pending:
            self._advance_street()
        elif self._pending and self._pending[0] != seat.spec.player_id:
            pass

    def _continue_until_human(self) -> None:
        while self._status == "playing":
            if len([seat for seat in self._seats if not seat.folded]) <= 1:
                self._finish_hand(showdown=False)
                return
            if not self._pending:
                self._advance_street()
                continue
            actor_id = self._pending[0]
            if actor_id == self.human_id:
                self._message = "Il tuo turno"
                return
            actor = self._seat(actor_id)
            if not actor.active:
                self._pending.pop(0)
                continue
            self._ai_act(actor)
        return


    def _position_for(self, seat: _Seat) -> str:
        positions = {
            2: ("BTN", "BB"),
            3: ("BTN", "SB", "BB"),
            4: ("BTN", "SB", "BB", "CO"),
            5: ("BTN", "SB", "BB", "UTG", "CO"),
            6: ("BTN", "SB", "BB", "UTG", "HJ", "CO"),
            7: ("BTN", "SB", "BB", "UTG", "UTG1", "HJ", "CO"),
            8: ("BTN", "SB", "BB", "UTG", "UTG1", "MP", "HJ", "CO"),
            9: ("BTN", "SB", "BB", "UTG", "UTG1", "UTG2", "MP", "HJ", "CO"),
        }
        button_id = self._specs[self._dealer_index].player_id
        button_index = next(i for i, current in enumerate(self._seats) if current.spec.player_id == button_id)
        offset = (self._seats.index(seat) - button_index) % len(self._seats)
        return positions[len(self._seats)][offset]

    def _opponent_tendencies(self, hero_id: str) -> dict[str, float]:
        totals: dict[str, int] = {}
        preflop: dict[str, int] = {}
        sample_count = 0
        for player_id, streets in self._history.items():
            if player_id == hero_id:
                continue
            for street, actions in streets.items():
                for action, count in actions.items():
                    totals[action] = totals.get(action, 0) + count
                    sample_count += count
                    if street == "preflop":
                        preflop[action] = preflop.get(action, 0) + count
        preflop_total = sum(preflop.values())
        aggression = totals.get("bet", 0) + totals.get("raise", 0) + totals.get("all_in", 0)
        calls = totals.get("call", 0)
        fold_denominator = totals.get("fold", 0) + calls + totals.get("raise", 0) + totals.get("all_in", 0)
        return {
            "vpip": (
                preflop.get("call", 0) + preflop.get("bet", 0)
                + preflop.get("raise", 0) + preflop.get("all_in", 0)
            ) / preflop_total if preflop_total else 0.0,
            "pfr": (
                preflop.get("bet", 0) + preflop.get("raise", 0) + preflop.get("all_in", 0)
            ) / preflop_total if preflop_total else 0.0,
            "aggression": aggression / (aggression + calls) if aggression + calls else 0.0,
            "fold_to_bet": totals.get("fold", 0) / fold_denominator if fold_denominator else 0.0,
            "sample_count": float(sample_count),
        }

    def _ai_act(self, seat: _Seat) -> None:
        opponents = sum(1 for other in self._seats if other.spec.player_id != seat.spec.player_id and not other.folded)
        current_icm_stacks = None
        if self._icm_stacks is not None:
            current_icm_stacks = dict(self._icm_stacks)
            for current_seat in self._seats:
                current_icm_stacks[current_seat.spec.player_id] = current_seat.stack
        decision = choose_ai_action(
            seat.hole,
            self._board,
            pot=self._pot,
            call_amount=min(self._to_call(seat), seat.stack),
            stack=seat.stack,
            street_committed=seat.street_committed,
            current_bet=self._current_bet,
            min_raise=self._last_raise,
            can_raise=self._can_raise(seat) and self._max_raise_to(seat) > self._current_bet,
            opponent_count=max(1, opponents),
            difficulty=self.ai_difficulty,
            profile=seat.spec.profile,
            tournament_format=self.tournament_format,
            tournament_stage=self.tournament_stage,
            seed=self._rng.randrange(0, 2**63),
            icm_stacks=current_icm_stacks,
            icm_payouts=self._icm_payouts,
            player_id=seat.spec.player_id,
            position=self._position_for(seat),
            big_blind=self._bb,
            opponent_tendencies=self._opponent_tendencies(seat.spec.player_id),
        )
        self._ai_decisions.append(decision)
        self._apply_action(seat, decision.action, decision.raise_to)

    def _advance_street(self) -> None:
        if len([seat for seat in self._seats if not seat.folded]) <= 1:
            self._finish_hand(showdown=False)
            return
        if len([seat for seat in self._seats if seat.active]) < 2:
            self._runout_and_showdown()
            return
        if self._street == "preflop":
            self._board.extend(self._deck.draw(3))
            self._street = "flop"
        elif self._street == "flop":
            self._board.extend(self._deck.draw(1))
            self._street = "turn"
        elif self._street == "turn":
            self._board.extend(self._deck.draw(1))
            self._street = "river"
        else:
            self._finish_hand(showdown=True)
            return
        for seat in self._seats:
            seat.street_committed = Decimal("0")
        self._current_bet = Decimal("0")
        self._last_raise = self._bb
        self._acted_since_full_raise = set()
        button_id = self._specs[self._dealer_index].player_id
        button_index = next(i for i, seat in enumerate(self._seats) if seat.spec.player_id == button_id)
        self._pending = self._order_after(button_index, require_call=False)
        self._message = f"Nuova street: {self._street}"

    def _runout_and_showdown(self) -> None:
        while len(self._board) < 5:
            self._board.extend(self._deck.draw(3 if len(self._board) == 0 else 1))
        self._street = "river"
        self._pending = []
        self._finish_hand(showdown=True)

    def _finish_hand(self, *, showdown: bool) -> None:
        live = [seat for seat in self._seats if not seat.folded]
        if len(live) == 1:
            winners = [live[0]]
            live[0].payout += self._pot
        else:
            if len(self._board) != 5:
                self._runout_and_showdown()
                return
            levels = sorted({seat.committed for seat in self._seats if seat.committed > 0})
            previous = Decimal("0")
            winners = []
            for level in levels:
                contributors = [seat for seat in self._seats if seat.committed >= level]
                layer = (level - previous) * len(contributors)
                eligible = [seat for seat in contributors if not seat.folded]
                previous = level
                if not eligible or layer <= 0:
                    continue
                scores = {seat.spec.player_id: evaluate_hand((*seat.hole, *self._board)).score for seat in eligible}
                best = max(scores.values())
                tied = [seat for seat in eligible if scores[seat.spec.player_id] == best]
                share = layer / Decimal(len(tied))
                remainder = layer - share * len(tied)
                for index, winner in enumerate(tied):
                    winner.payout += share + (remainder if index == 0 else Decimal("0"))
                    if winner not in winners:
                        winners.append(winner)
        for seat in self._seats:
            self._stacks[seat.spec.player_id] = seat.stack + seat.payout
            seat.stack = self._stacks[seat.spec.player_id]
        self._last_hand = HumanHandSummary(
            hand_id=self._hand_id,
            board=tuple(self._board),
            pot=self._pot,
            winners=tuple(seat.spec.player_id for seat in winners),
            net_by_player=tuple((seat.spec.player_id, seat.payout - seat.committed) for seat in self._seats),
            showdown=showdown,
        )
        self._pending = []
        self._status = "complete"
        self._message = "Mano completata: " + ", ".join(self._last_hand.winners)

