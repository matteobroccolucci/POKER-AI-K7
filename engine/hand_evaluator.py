"""Texas Hold'em five-to-seven-card hand evaluation."""
from collections import Counter
from dataclasses import dataclass
from enum import IntEnum
from itertools import combinations
from typing import Sequence

from engine.cards import Card, validate_cards


class HandCategory(IntEnum):
    HIGH_CARD = 0
    ONE_PAIR = 1
    TWO_PAIR = 2
    THREE_OF_A_KIND = 3
    STRAIGHT = 4
    FLUSH = 5
    FULL_HOUSE = 6
    FOUR_OF_A_KIND = 7
    STRAIGHT_FLUSH = 8
    ROYAL_FLUSH = 9


CATEGORY_NAMES = {
    HandCategory.HIGH_CARD: "high card",
    HandCategory.ONE_PAIR: "one pair",
    HandCategory.TWO_PAIR: "two pair",
    HandCategory.THREE_OF_A_KIND: "three of a kind",
    HandCategory.STRAIGHT: "straight",
    HandCategory.FLUSH: "flush",
    HandCategory.FULL_HOUSE: "full house",
    HandCategory.FOUR_OF_A_KIND: "four of a kind",
    HandCategory.STRAIGHT_FLUSH: "straight flush",
    HandCategory.ROYAL_FLUSH: "royal flush",
}


@dataclass(frozen=True)
class HandRank:
    category: HandCategory
    tiebreak: tuple[int, ...]
    best_five: tuple[Card, ...]

    @property
    def score(self) -> tuple[int, ...]:
        return (int(self.category), *self.tiebreak)

    @property
    def name(self) -> str:
        return CATEGORY_NAMES[self.category]

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, HandRank):
            return NotImplemented
        return self.score < other.score

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, HandRank):
            return NotImplemented
        return self.score == other.score

    def __hash__(self) -> int:
        return hash(self.score)


def _straight_high(ranks: Sequence[int]) -> int | None:
    unique = sorted(set(ranks), reverse=True)
    if 14 in unique:
        unique.append(1)
    for index in range(len(unique) - 4):
        window = unique[index:index + 5]
        if len(window) == 5 and window[0] - window[4] == 4:
            return window[0]
    return None


def evaluate_five(cards: Sequence[Card]) -> HandRank:
    hand = validate_cards(cards)
    if len(hand) != 5:
        raise ValueError("evaluate_five requires exactly five cards")

    ranks = [card.rank for card in hand]
    counts = Counter(ranks)
    groups = sorted(((count, rank) for rank, count in counts.items()), reverse=True)
    flush = len({card.suit for card in hand}) == 1
    straight_high = _straight_high(ranks)

    if flush and straight_high == 14:
        category, tie = HandCategory.ROYAL_FLUSH, ()
    elif flush and straight_high:
        category, tie = HandCategory.STRAIGHT_FLUSH, (straight_high,)
    elif groups[0][0] == 4:
        quad = groups[0][1]
        kicker = max(rank for rank in ranks if rank != quad)
        category, tie = HandCategory.FOUR_OF_A_KIND, (quad, kicker)
    elif groups[0][0] == 3 and groups[1][0] == 2:
        category, tie = HandCategory.FULL_HOUSE, (groups[0][1], groups[1][1])
    elif flush:
        category, tie = HandCategory.FLUSH, tuple(sorted(ranks, reverse=True))
    elif straight_high:
        category, tie = HandCategory.STRAIGHT, (straight_high,)
    elif groups[0][0] == 3:
        trip = groups[0][1]
        kickers = sorted((rank for rank in ranks if rank != trip), reverse=True)
        category, tie = HandCategory.THREE_OF_A_KIND, (trip, *kickers)
    elif groups[0][0] == 2 and groups[1][0] == 2:
        pairs = sorted((groups[0][1], groups[1][1]), reverse=True)
        kicker = max(rank for rank in ranks if rank not in pairs)
        category, tie = HandCategory.TWO_PAIR, (*pairs, kicker)
    elif groups[0][0] == 2:
        pair = groups[0][1]
        kickers = sorted((rank for rank in ranks if rank != pair), reverse=True)
        category, tie = HandCategory.ONE_PAIR, (pair, *kickers)
    else:
        category, tie = HandCategory.HIGH_CARD, tuple(sorted(ranks, reverse=True))

    return HandRank(category, tuple(tie), tuple(hand))


def evaluate_hand(cards: Sequence[Card]) -> HandRank:
    hand = validate_cards(cards)
    if len(hand) not in (5, 6, 7):
        raise ValueError("evaluate_hand requires 5, 6 or 7 unique cards")
    return max(evaluate_five(combo) for combo in combinations(hand, 5))



def evaluate_hand_score(cards: Sequence[Card]) -> tuple[int, ...]:
    """Fast score-only evaluator for 5–7 cards, for Monte Carlo hot loops."""
    hand = validate_cards(cards)
    if len(hand) not in (5, 6, 7):
        raise ValueError("evaluate_hand_score requires 5, 6 or 7 unique cards")

    rank_counts = Counter(card.rank for card in hand)
    ranks_desc = sorted(rank_counts, reverse=True)
    suit_ranks: dict[str, list[int]] = {}
    for card in hand:
        suit_ranks.setdefault(card.suit, []).append(card.rank)

    flush_ranks = next(
        (sorted(ranks, reverse=True) for ranks in suit_ranks.values() if len(ranks) >= 5),
        None,
    )
    if flush_ranks is not None:
        straight_flush_high = _straight_high(flush_ranks)
        if straight_flush_high is not None:
            if straight_flush_high == 14:
                return (int(HandCategory.ROYAL_FLUSH),)
            return (int(HandCategory.STRAIGHT_FLUSH), straight_flush_high)

    groups = sorted(
        ((count, rank) for rank, count in rank_counts.items()),
        reverse=True,
    )
    if groups[0][0] == 4:
        quad = groups[0][1]
        kicker = max(rank for rank in ranks_desc if rank != quad)
        return (int(HandCategory.FOUR_OF_A_KIND), quad, kicker)

    trips = sorted((rank for rank, count in rank_counts.items() if count >= 3), reverse=True)
    pairs = sorted((rank for rank, count in rank_counts.items() if count >= 2), reverse=True)
    if trips:
        full_house_pairs = sorted(
            [rank for rank in trips[1:]] + [rank for rank in pairs if rank != trips[0]],
            reverse=True,
        )
        if full_house_pairs:
            return (int(HandCategory.FULL_HOUSE), trips[0], full_house_pairs[0])

    if flush_ranks is not None:
        return (int(HandCategory.FLUSH), *flush_ranks[:5])

    straight_high = _straight_high(ranks_desc)
    if straight_high is not None:
        return (int(HandCategory.STRAIGHT), straight_high)

    if trips:
        trip = trips[0]
        kickers = [rank for rank in ranks_desc for _ in range(rank_counts[rank]) if rank != trip]
        return (int(HandCategory.THREE_OF_A_KIND), trip, *kickers[:2])

    if len(pairs) >= 2:
        high_pair, low_pair = pairs[:2]
        kicker = max(rank for rank in ranks_desc if rank not in (high_pair, low_pair))
        return (int(HandCategory.TWO_PAIR), high_pair, low_pair, kicker)

    if pairs:
        pair = pairs[0]
        kickers = [rank for rank in ranks_desc for _ in range(rank_counts[rank]) if rank != pair]
        return (int(HandCategory.ONE_PAIR), pair, *kickers[:3])

    return (int(HandCategory.HIGH_CARD), *ranks_desc[:5])


def evaluate_showdown(
    players: dict[str, Sequence[Card]], board: Sequence[Card]
) -> list[str]:
    community = validate_cards(board)
    if len(community) != 5:
        raise ValueError("showdown requires a five-card board")
    if len(players) < 2:
        raise ValueError("showdown requires at least two players")

    ranks = {}
    seen = list(community)
    for player_id, hole in players.items():
        validated = validate_cards(hole)
        if len(validated) != 2:
            raise ValueError(f"{player_id}: exactly two hole cards required")
        if set(seen).intersection(validated):
            raise ValueError("duplicate card between players or board")
        seen.extend(validated)
        ranks[player_id] = evaluate_hand((*validated, *community)).score

    best = max(ranks.values())
    return [player_id for player_id, score in ranks.items() if score == best]
