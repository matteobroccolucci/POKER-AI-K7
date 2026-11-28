"""Card model, deterministic deck and Hold’em card validation."""
from dataclasses import dataclass
import random
from typing import Iterable, Sequence


SUITS = ("h", "d", "c", "s")
RANK_LABELS = {
    2: "2", 3: "3", 4: "4", 5: "5", 6: "6", 7: "7",
    8: "8", 9: "9", 10: "T", 11: "J", 12: "Q", 13: "K", 14: "A",
}
LABEL_RANKS = {label: rank for rank, label in RANK_LABELS.items()}


@dataclass(frozen=True, order=True)
class Card:
    rank: int
    suit: str

    def __post_init__(self) -> None:
        if isinstance(self.rank, bool) or not isinstance(self.rank, int):
            raise TypeError("rank must be an integer")
        if not 2 <= self.rank <= 14:
            raise ValueError("rank must be between 2 and 14")
        if not isinstance(self.suit, str):
            raise TypeError("suit must be a string")
        if self.suit not in SUITS:
            raise ValueError("suit must be one of h, d, c, s")

    def __str__(self) -> str:
        return f"{RANK_LABELS[self.rank]}{self.suit}"

    @classmethod
    def from_string(cls, label: str) -> "Card":
        if not isinstance(label, str) or len(label) not in (2, 3):
            raise ValueError("card label must be like As, Td or 10h")
        rank_text, suit = label[:-1].upper(), label[-1].lower()
        rank = 10 if rank_text == "10" else LABEL_RANKS.get(rank_text)
        if rank is None:
            raise ValueError(f"invalid rank: {rank_text}")
        return cls(rank, suit)


class Deck:
    def __init__(self, seed: int | None = None):
        if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
            raise TypeError("seed must be an integer or None")
        self._seed = seed
        self._rng = random.Random(seed)
        self.reset()

    def reset(self) -> None:
        self._cards = [Card(rank, suit) for suit in SUITS for rank in range(2, 15)]
        self._rng = random.Random(self._seed)

    def shuffle(self) -> None:
        self._rng.shuffle(self._cards)

    def draw(self, count: int = 1) -> list[Card]:
        if isinstance(count, bool) or not isinstance(count, int):
            raise TypeError("count must be an integer")
        if count < 0:
            raise ValueError("count cannot be negative")
        if count > len(self._cards):
            raise ValueError("not enough cards remaining")
        if count == 0:
            return []
        drawn = self._cards[:count]
        del self._cards[:count]
        return drawn

    def draw_one(self) -> Card:
        return self.draw(1)[0]

    def draw_many(self, count: int) -> list[Card]:
        return self.draw(count)

    @property
    def remaining(self) -> int:
        return len(self._cards)


def validate_cards(cards: Iterable[Card]) -> tuple[Card, ...]:
    result = tuple(cards)
    if any(not isinstance(card, Card) for card in result):
        raise TypeError("all items must be Card instances")
    if len(set(result)) != len(result):
        raise ValueError("duplicate physical cards")
    return result


def validate_holdem_hand(
    hole_cards: Sequence[Card], board: Sequence[Card]
) -> tuple[tuple[Card, ...], tuple[Card, ...]]:
    hole = validate_cards(hole_cards)
    community = validate_cards(board)
    if len(hole) != 2:
        raise ValueError("Hold’em requires exactly two hole cards")
    if len(community) not in (0, 3, 4, 5):
        raise ValueError("board must contain 0, 3, 4 or 5 cards")
    validate_cards((*hole, *community))
    return hole, community
