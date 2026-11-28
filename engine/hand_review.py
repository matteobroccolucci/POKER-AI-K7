"""Offline decision history and post-session hand review."""

from dataclasses import dataclass
import math
from typing import Literal, Sequence


Action = Literal["fold", "call", "raise"]


def _finite_number(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a number")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


@dataclass(frozen=True)
class DecisionRecord:
    """One observed decision and its modeled EV alternatives."""

    hand_id: str
    street: str
    chosen_action: Action
    recommended_action: Action
    fold_ev: float
    call_ev: float
    raise_ev: float | None = None
    realized_net: float | None = None
    notes: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.hand_id, str) or not self.hand_id.strip():
            raise ValueError("hand_id must be a non-empty string")
        if not isinstance(self.street, str) or self.street.lower() not in {
            "preflop", "flop", "turn", "river"
        }:
            raise ValueError("street must be preflop, flop, turn or river")
        allowed = {"fold", "call", "raise"}
        if self.chosen_action not in allowed:
            raise ValueError("chosen_action must be fold, call or raise")
        if self.recommended_action not in allowed:
            raise ValueError("recommended_action must be fold, call or raise")
        for name in ("fold_ev", "call_ev"):
            object.__setattr__(self, name, _finite_number(name, getattr(self, name)))
        if self.raise_ev is not None:
            object.__setattr__(self, "raise_ev", _finite_number("raise_ev", self.raise_ev))
        if self.realized_net is not None:
            object.__setattr__(
                self, "realized_net", _finite_number("realized_net", self.realized_net)
            )
        if not isinstance(self.notes, str):
            raise TypeError("notes must be a string")
        if self.chosen_action == "raise" and self.raise_ev is None:
            raise ValueError("raise_ev is required when chosen_action is raise")
        if self.recommended_action == "raise" and self.raise_ev is None:
            raise ValueError("raise_ev is required when recommended_action is raise")

    @property
    def chosen_ev(self) -> float:
        return {
            "fold": self.fold_ev,
            "call": self.call_ev,
            "raise": self.raise_ev,
        }[self.chosen_action]  # type: ignore[return-value]

    @property
    def best_available_ev(self) -> float:
        values = [self.fold_ev, self.call_ev]
        if self.raise_ev is not None:
            values.append(self.raise_ev)
        return max(values)

    @property
    def decision_regret(self) -> float:
        """EV sacrificed versus the best modeled alternative, never negative."""
        return max(0.0, self.best_available_ev - self.chosen_ev)

    @property
    def followed_recommendation(self) -> bool:
        return self.chosen_action == self.recommended_action


@dataclass(frozen=True)
class ReviewSummary:
    hands: int
    decisions_with_outcome: int
    followed_recommendation: int
    total_realized_net: float
    total_chosen_ev: float
    total_best_ev: float
    total_decision_regret: float
    average_decision_regret: float
    action_counts: tuple[tuple[str, int], ...]


class DecisionHistory:
    """In-memory ordered history for offline review; hand IDs must be unique."""

    def __init__(self) -> None:
        self._records: list[DecisionRecord] = []
        self._hand_ids: set[str] = set()

    def add(self, record: DecisionRecord) -> None:
        if not isinstance(record, DecisionRecord):
            raise TypeError("record must be a DecisionRecord")
        if record.hand_id in self._hand_ids:
            raise ValueError(f"duplicate hand_id: {record.hand_id}")
        self._records.append(record)
        self._hand_ids.add(record.hand_id)

    def extend(self, records: Sequence[DecisionRecord]) -> None:
        if isinstance(records, (str, bytes)) or not isinstance(records, Sequence):
            raise TypeError("records must be a sequence of DecisionRecord objects")
        incoming_ids: set[str] = set()
        for record in records:
            if not isinstance(record, DecisionRecord):
                raise TypeError("all records must be DecisionRecord objects")
            if record.hand_id in self._hand_ids or record.hand_id in incoming_ids:
                raise ValueError(f"duplicate hand_id: {record.hand_id}")
            incoming_ids.add(record.hand_id)
        for record in records:
            self.add(record)

    def records(self) -> tuple[DecisionRecord, ...]:
        return tuple(self._records)

    def review(self, *, street: str | None = None) -> ReviewSummary:
        selected = self._records
        if street is not None:
            if not isinstance(street, str):
                raise TypeError("street filter must be a string")
            normalized = street.lower()
            if normalized not in {"preflop", "flop", "turn", "river"}:
                raise ValueError("invalid street filter")
            selected = [record for record in selected if record.street.lower() == normalized]

        count = len(selected)
        outcomes = [record.realized_net for record in selected if record.realized_net is not None]
        total_realized = math.fsum(outcomes)
        total_chosen = math.fsum(record.chosen_ev for record in selected)
        total_best = math.fsum(record.best_available_ev for record in selected)
        regret = math.fsum(record.decision_regret for record in selected)
        actions = tuple(
            (action, sum(record.chosen_action == action for record in selected))
            for action in ("fold", "call", "raise")
        )
        return ReviewSummary(
            hands=count,
            decisions_with_outcome=len(outcomes),
            followed_recommendation=sum(
                record.followed_recommendation for record in selected
            ),
            total_realized_net=total_realized,
            total_chosen_ev=total_chosen,
            total_best_ev=total_best,
            total_decision_regret=regret,
            average_decision_regret=regret / count if count else 0.0,
            action_counts=actions,
        )

    def __len__(self) -> int:
        return len(self._records)
