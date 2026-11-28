"""Weighted Hold'em hand ranges and standard preflop notation expansion."""

from dataclasses import dataclass
import math
from typing import Iterable, Sequence

from engine.cards import Card, RANK_LABELS, SUITS, validate_cards


RANKS_DESC = tuple(range(14, 1, -1))
LABEL_TO_RANK = {label: rank for rank, label in RANK_LABELS.items()}


def _validate_weight(weight: float) -> float:
    if isinstance(weight, bool) or not isinstance(weight, (int, float)):
        raise TypeError("weight must be a number")
    value = float(weight)
    if not math.isfinite(value) or not 0.0 <= value <= 1.0:
        raise ValueError("weight must be finite and between 0 and 1")
    return value


def _rank_from_label(label: str) -> int:
    rank = LABEL_TO_RANK.get(label.upper())
    if rank is None:
        raise ValueError(f"invalid rank label: {label}")
    return rank


def _class_ranks(notation: str) -> tuple[int, int, str, bool]:
    """Return high rank, low rank, suitedness, and whether it is a pair."""
    if not isinstance(notation, str):
        raise TypeError("hand class notation must be a string")
    token = notation.strip()
    if token.endswith("+"):
        token = token[:-1]
        plus = True
    else:
        plus = False

    if len(token) not in (2, 3):
        raise ValueError(f"invalid hand class notation: {notation!r}")
    high = _rank_from_label(token[0])
    low = _rank_from_label(token[1])

    if high < low:
        raise ValueError("hand class ranks must be in descending order")
    if len(token) == 2:
        suitedness = "p" if high == low else "a"
    else:
        suitedness = token[2].lower()
        if suitedness not in ("s", "o"):
            raise ValueError("hand class suffix must be s or o")
        if high == low:
            raise ValueError("pairs cannot have suited or offsuit suffixes")

    if plus and high == low:
        return high, low, suitedness, True
    if plus and high == 14:
        return high, low, suitedness, False
    if plus:
        raise ValueError("plus notation is supported only for pairs or ace-high hands")
    return high, low, suitedness, high == low


def expand_hand_class(notation: str) -> tuple[tuple[Card, Card], ...]:
    """Expand classes such as AA, QQ+, AKs, A5s+, KTo and AKo to combos."""
    high, low, suitedness, is_pair = _class_ranks(notation)
    plus = notation.strip().endswith("+")
    classes: list[tuple[int, int]] = []

    if is_pair:
        pair_ranks = range(high, 15) if plus else (high,)
        classes = [(rank, rank) for rank in pair_ranks]
    elif plus:
        classes = [(high, rank) for rank in range(low, high)]
    else:
        classes = [(high, low)]

    combos: list[tuple[Card, Card]] = []
    for first_rank, second_rank in classes:
        for first_suit in SUITS:
            for second_suit in SUITS:
                if first_rank == second_rank:
                    if first_suit >= second_suit:
                        continue
                elif suitedness == "s" and first_suit != second_suit:
                    continue
                elif suitedness == "o" and first_suit == second_suit:
                    continue
                combo = tuple(sorted((
                    Card(first_rank, first_suit),
                    Card(second_rank, second_suit),
                )))
                combos.append(combo)
    return tuple(sorted(combos))


@dataclass(frozen=True)
class WeightedCombo:
    cards: tuple[Card, Card]
    weight: float


class HandRange:
    """A mutable collection of two-card combinations with weights in [0, 1]."""

    def __init__(self) -> None:
        self._weights: dict[tuple[Card, Card], float] = {}

    def add_combo(self, cards: Sequence[Card], weight: float = 1.0) -> None:
        combo = validate_cards(cards)
        if len(combo) != 2:
            raise ValueError("a range combo must contain exactly two cards")
        value = _validate_weight(weight)
        key = tuple(sorted(combo))
        if value == 0.0:
            self._weights.pop(key, None)
        else:
            self._weights[key] = value

    def add_class(self, notation: str, weight: float = 1.0) -> None:
        value = _validate_weight(weight)
        for combo in expand_hand_class(notation):
            self.add_combo(combo, value)

    def remove_combo(self, cards: Sequence[Card]) -> None:
        combo = validate_cards(cards)
        if len(combo) != 2:
            raise ValueError("a range combo must contain exactly two cards")
        self._weights.pop(tuple(sorted(combo)), None)

    def weighted_combos(
        self, blockers: Iterable[Card] = ()
    ) -> tuple[WeightedCombo, ...]:
        blocked = set(validate_cards(blockers))
        return tuple(
            WeightedCombo(combo, weight)
            for combo, weight in sorted(self._weights.items())
            if not blocked.intersection(combo)
        )

    @property
    def combo_count(self) -> int:
        return len(self._weights)

    @property
    def total_weight(self) -> float:
        return math.fsum(self._weights.values())

    def __len__(self) -> int:
        return self.combo_count

    def __iter__(self):
        return iter(self.weighted_combos())


def parse_range(expression: str) -> HandRange:
    """Parse comma-separated standard classes, optionally with @weight.

    Examples: 'AA, AKs, AKo' or 'QQ+@0.5, A5s+@0.25'.
    """
    if not isinstance(expression, str):
        raise TypeError("range expression must be a string")
    result = HandRange()
    tokens = [part.strip() for part in expression.split(",")]
    if not tokens or any(not token for token in tokens):
        raise ValueError("range expression contains an empty class")

    for token in tokens:
        if "@" in token:
            if token.count("@") != 1:
                raise ValueError(f"invalid weighted class: {token!r}")
            notation, raw_weight = token.split("@", 1)
            if not raw_weight:
                raise ValueError(f"missing weight in class: {token!r}")
            try:
                weight = float(raw_weight)
            except ValueError as exc:
                raise ValueError(f"invalid weight in class: {token!r}") from exc
        else:
            notation, weight = token, 1.0
        result.add_class(notation, weight)
    return result
