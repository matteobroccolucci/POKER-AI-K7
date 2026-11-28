"""Offline PokerStars text hand-history importer and post-session summaries.

This module only parses text files supplied by the user. It does not connect
to poker clients, inspect their windows, or provide in-game assistance.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
import re
from typing import Iterable

from engine.cards import Card, validate_cards


class HandHistoryParseError(ValueError):
    """Raised when a hand-history block cannot be parsed safely."""


@dataclass(frozen=True)
class ImportedSeat:
    seat: int
    player_id: str
    starting_stack: Decimal


@dataclass(frozen=True)
class ImportedAction:
    player_id: str
    street: str
    action: str
    amount: Decimal = Decimal("0")
    raise_to: Decimal | None = None


@dataclass(frozen=True)
class ImportedHand:
    hand_id: str
    game: str
    limit: str
    small_blind: Decimal | None
    big_blind: Decimal | None
    currency: str | None
    played_at: datetime | None
    table_name: str | None
    max_seats: int | None
    button_seat: int | None
    seats: tuple[ImportedSeat, ...]
    hero: str | None
    hero_hole: tuple[Card, ...]
    board: tuple[Card, ...]
    actions: tuple[ImportedAction, ...]
    collected: tuple[tuple[str, Decimal], ...]
    total_pot: Decimal | None
    rake: Decimal | None
    source_index: int

    @property
    def players(self) -> tuple[str, ...]:
        return tuple(seat.player_id for seat in self.seats)

    @property
    def contributions(self) -> dict[str, Decimal]:
        totals: dict[str, Decimal] = defaultdict(Decimal)
        for action in self.actions:
            if action.action in {
                "small_blind", "big_blind", "ante", "call", "bet", "raise", "uncalled_return"
            }:
                totals[action.player_id] += action.amount
        return dict(totals)

    @property
    def net_results(self) -> dict[str, Decimal]:
        contributions = self.contributions
        collected: dict[str, Decimal] = defaultdict(Decimal)
        for player_id, amount in self.collected:
            collected[player_id] += amount
        return {
            player: collected.get(player, Decimal("0"))
            - contributions.get(player, Decimal("0"))
            for player in self.players
        }

    def position_of(self, player_id: str) -> str | None:
        if self.button_seat is None:
            return None
        ordered = sorted(self.seats, key=lambda seat: seat.seat)
        if not ordered or player_id not in {seat.player_id for seat in ordered}:
            return None
        button_index = next(
            (index for index, seat in enumerate(ordered)
             if seat.seat == self.button_seat),
            None,
        )
        if button_index is None:
            return None
        clockwise = ordered[button_index:] + ordered[:button_index]
        count = len(clockwise)
        labels = {
            2: ("BTN/SB", "BB"),
            3: ("BTN", "SB", "BB"),
            4: ("BTN", "SB", "BB", "UTG"),
            5: ("BTN", "SB", "BB", "UTG", "CO"),
            6: ("BTN", "SB", "BB", "UTG", "MP", "CO"),
            7: ("BTN", "SB", "BB", "UTG", "MP", "HJ", "CO"),
            8: ("BTN", "SB", "BB", "UTG", "UTG+1", "MP", "HJ", "CO"),
            9: ("BTN", "SB", "BB", "UTG", "UTG+1", "MP", "LJ", "HJ", "CO"),
        }.get(count)
        if labels is None:
            return None
        for seat, label in zip(clockwise, labels):
            if seat.player_id == player_id:
                return label
        return None


@dataclass(frozen=True)
class ImportIssue:
    source_index: int
    message: str


@dataclass(frozen=True)
class ImportResult:
    hands: tuple[ImportedHand, ...]
    issues: tuple[ImportIssue, ...]


@dataclass(frozen=True)
class PlayerSummary:
    player_id: str
    hands: int
    vpip_hands: int
    pfr_hands: int
    net: Decimal
    vpip: float
    pfr: float


@dataclass(frozen=True)
class PositionSummary:
    position: str
    hands: int
    vpip_hands: int
    pfr_hands: int
    net: Decimal
    vpip: float
    pfr: float


@dataclass(frozen=True)
class HandHistorySummary:
    hands_imported: int
    players: tuple[PlayerSummary, ...]
    positions: tuple[PositionSummary, ...]


_HAND_START = re.compile(r"(?m)^PokerStars Hand #([^:]+):.*$")
_SEAT = re.compile(
    r"^Seat\s+(\d+):\s+(.+?)\s+\(([^()]*)\)(?:\s+.*)?$",
    re.IGNORECASE,
)
_AMOUNT = re.compile(r"^\$?(-?\d+(?:\.\d+)?)$")
_CARD_TOKEN = re.compile(r"(?<![A-Za-z0-9])(?:10|[2-9TJQKA])[hdcs](?![A-Za-z0-9])", re.I)


def _money(value: str) -> Decimal:
    cleaned = value.strip().replace(",", "")
    match = _AMOUNT.fullmatch(cleaned)
    if not match:
        raise HandHistoryParseError(f"invalid monetary amount: {value!r}")
    amount = Decimal(match.group(1))
    if not amount.is_finite():
        raise HandHistoryParseError("monetary amount must be finite")
    return amount


def _cards(value: str) -> tuple[Card, ...]:
    tokens = _CARD_TOKEN.findall(value)
    try:
        cards = tuple(Card.from_string(token) for token in tokens)
        return validate_cards(cards)
    except (TypeError, ValueError) as exc:
        raise HandHistoryParseError(f"invalid or duplicate cards: {exc}") from None


def _parse_timestamp(header: str) -> datetime | None:
    match = re.search(
        r"\s-\s(\d{4}/\d{2}/\d{2}\s+\d{2}:\d{2}:\d{2})",
        header,
    )
    if not match:
        return None
    try:
        return datetime.strptime(match.group(1), "%Y/%m/%d %H:%M:%S")
    except ValueError:
        return None


def _parse_hand(block: str, source_index: int) -> ImportedHand:
    lines = block.splitlines()
    if not lines:
        raise HandHistoryParseError("empty hand block")
    header = lines[0].strip()
    id_match = re.match(r"PokerStars Hand #([^:]+):\s*(.*)$", header)
    if not id_match:
        raise HandHistoryParseError("missing PokerStars hand header")
    hand_id, game = id_match.groups()
    if "hold'em" not in game.lower():
        raise HandHistoryParseError("only Hold'em hand histories are supported")
    if "no limit" not in game.lower():
        raise HandHistoryParseError("only No-Limit Hold'em hand histories are supported")

    stakes_match = re.search(r"\(([^()]*/[^()]*)\)", game)
    small_blind = big_blind = None
    currency = None
    limit = "unknown"
    if stakes_match:
        stake_text = stakes_match.group(1)
        stake_parts = stake_text.split("/")
        if len(stake_parts) == 2:
            small_blind = _money(stake_parts[0].strip().split()[0])
            right = stake_parts[1].strip().split()
            big_blind = _money(right[0])
            currency = right[1] if len(right) > 1 else None
            limit = "no-limit" if "no limit" in game.lower() else "unknown"

    table_name = None
    max_seats = None
    button_seat = None
    seats: list[ImportedSeat] = []
    hero = None
    hero_hole: tuple[Card, ...] = ()
    board: tuple[Card, ...] = ()
    collected: list[tuple[str, Decimal]] = []
    actions: list[ImportedAction] = []
    total_pot = rake = None
    street = "preflop"

    for line in lines[1:]:
        stripped = line.strip()
        table_match = re.match(r"Table\s+'(.+?)'\s+(\d+)-max", stripped, re.I)
        if table_match:
            table_name = table_match.group(1)
            max_seats = int(table_match.group(2))
        button_match = re.search(r"Seat #(\d+) is the button", stripped, re.I)
        if button_match:
            button_seat = int(button_match.group(1))
            continue
        seat_match = _SEAT.match(stripped)
        if seat_match:
            seat_number, player_id, stack_text = seat_match.groups()
            stack_match = re.match(r"\s*([^ ]+)", stack_text)
            if not stack_match:
                raise HandHistoryParseError(f"invalid stack for {player_id}")
            seats.append(
                ImportedSeat(int(seat_number), player_id, _money(stack_match.group(1)))
            )
            continue
        dealt_match = re.match(r"Dealt to (.+?)\s+\[([^]]+)\]", stripped)
        if dealt_match:
            hero = dealt_match.group(1)
            hero_hole = _cards(dealt_match.group(2))
            if len(hero_hole) != 2:
                raise HandHistoryParseError("hero must have exactly two hole cards")
            continue

        if stripped.startswith("*** FLOP ***"):
            street = "flop"
            match = re.search(r"\[([^]]+)\]", stripped)
            if match:
                board = _cards(match.group(1))
            continue
        if stripped.startswith("*** TURN ***"):
            street = "turn"
            groups = re.findall(r"\[([^]]+)\]", stripped)
            if groups:
                board = _cards(" ".join(groups))
            continue
        if stripped.startswith("*** RIVER ***"):
            street = "river"
            groups = re.findall(r"\[([^]]+)\]", stripped)
            if groups:
                board = _cards(" ".join(groups))
            continue
        if stripped.startswith("***"):
            if "SUMMARY" in stripped:
                street = "summary"
            elif "SHOW DOWN" in stripped:
                street = "showdown"
            continue

        uncalled_match = re.match(
            r"Uncalled bet [(][$]?([0-9]+(?:[.][0-9]+)?)[)] returned to (.+)$",
            stripped,
            re.I,
        )
        if uncalled_match:
            amount_text, returned_to = uncalled_match.groups()
            actions.append(
                ImportedAction(returned_to, street, "uncalled_return", -_money(amount_text))
            )
            continue

        collected_match = re.match(
            r"(.+?) collected \$?(\d+(?:\.\d+)?) from (?:(?:main|side) )?pot",
            stripped,
            re.I,
        )
        if collected_match:
            collected.append(
                (collected_match.group(1), _money(collected_match.group(2)))
            )
            continue

        action_match = re.match(r"^(.+?):\s+(.+)$", stripped)
        if action_match:
            player_id, detail = action_match.groups()
            patterns = (
                ("posts small blind", "small_blind"),
                ("posts big blind", "big_blind"),
                ("posts the ante", "ante"),
                ("folds", "fold"),
                ("checks", "check"),
                ("calls", "call"),
                ("bets", "bet"),
                ("raises", "raise"),
            )
            matched = False
            for phrase, action in patterns:
                if detail.lower().startswith(phrase):
                    matched = True
                    amount = Decimal("0")
                    raise_to = None
                    if action in {"small_blind", "big_blind", "ante", "call", "bet"}:
                        amount_match = re.search(r"\$?\d+(?:\.\d+)?", detail)
                        if amount_match:
                            amount = _money(amount_match.group(0))
                    elif action == "raise":
                        raise_match = re.search(
                            r"raises\s+\$?(\d+(?:\.\d+)?)\s+to\s+\$?(\d+(?:\.\d+)?)",
                            detail,
                            re.I,
                        )
                        if not raise_match:
                            raise HandHistoryParseError(
                                f"unrecognized raise syntax: {detail}"
                            )
                        amount = _money(raise_match.group(1))
                        raise_to = _money(raise_match.group(2))
                    actions.append(ImportedAction(player_id, street, action, amount, raise_to))
                    break
            if matched:
                continue

            collect_match = re.match(r"collected\s+\$?(\d+(?:\.\d+)?)", detail, re.I)
            if collect_match:
                collected.append((player_id, _money(collect_match.group(1))))
                continue

        if "Total pot" in stripped:
            total_match = re.search(r"Total pot\s+\$?(\d+(?:\.\d+)?)", stripped, re.I)
            rake_match = re.search(r"Rake\s+\$?(\d+(?:\.\d+)?)", stripped, re.I)
            if total_match:
                total_pot = _money(total_match.group(1))
            if rake_match:
                rake = _money(rake_match.group(1))

    if not seats:
        raise HandHistoryParseError("hand has no parsed seat entries")
    if len({seat.player_id for seat in seats}) != len(seats):
        raise HandHistoryParseError("duplicate player names in seat list")
    if len({seat.seat for seat in seats}) != len(seats):
        raise HandHistoryParseError("duplicate seat numbers")
    if hero is not None and hero not in {seat.player_id for seat in seats}:
        raise HandHistoryParseError("hero is not present in the seat list")
    if len(board) not in (0, 3, 4, 5):
        raise HandHistoryParseError("community board must contain 0, 3, 4 or 5 cards")
    if hero_hole and board:
        try:
            validate_cards((*hero_hole, *board))
        except ValueError:
            raise HandHistoryParseError("hero hole cards overlap community cards") from None
    if button_seat is not None and button_seat not in {seat.seat for seat in seats}:
        raise HandHistoryParseError("button seat is not occupied")

    return ImportedHand(
        hand_id=hand_id,
        game=game,
        limit=limit,
        small_blind=small_blind,
        big_blind=big_blind,
        currency=currency,
        played_at=_parse_timestamp(header),
        table_name=table_name,
        max_seats=max_seats,
        button_seat=button_seat,
        seats=tuple(seats),
        hero=hero,
        hero_hole=hero_hole,
        board=board,
        actions=tuple(actions),
        collected=tuple(collected),
        total_pot=total_pot,
        rake=rake,
        source_index=source_index,
    )


def import_pokerstars_text(text: str, *, strict: bool = True) -> ImportResult:
    """Import one or more PokerStars text hand histories, preserving source order."""
    if not isinstance(text, str):
        raise TypeError("hand history input must be text")
    if not isinstance(strict, bool):
        raise TypeError("strict must be a boolean")
    matches = list(_HAND_START.finditer(text))
    if not matches:
        raise HandHistoryParseError("no PokerStars hand headers found")
    hands: list[ImportedHand] = []
    issues: list[ImportIssue] = []
    for index, match in enumerate(matches, start=1):
        end = matches[index].start() if index < len(matches) else len(text)
        block = text[match.start():end].strip()
        try:
            hands.append(_parse_hand(block, index))
        except (HandHistoryParseError, ArithmeticError, ValueError) as exc:
            issue = ImportIssue(index, str(exc))
            issues.append(issue)
            if strict:
                raise HandHistoryParseError(
                    f"hand block {index} (#{match.group(1)}): {exc}"
                ) from None
    return ImportResult(tuple(hands), tuple(issues))


def summarize_hand_histories(
    hands: Iterable[ImportedHand],
    *,
    player_id: str | None = None,
) -> HandHistorySummary:
    """Aggregate offline VPIP/PFR and realized results by player and position."""
    materialized = tuple(hands)
    if any(not isinstance(hand, ImportedHand) for hand in materialized):
        raise TypeError("hands must contain ImportedHand objects")
    player_hands: dict[str, int] = defaultdict(int)
    player_vpip: dict[str, int] = defaultdict(int)
    player_pfr: dict[str, int] = defaultdict(int)
    player_net: dict[str, Decimal] = defaultdict(Decimal)
    position_hands: dict[str, int] = defaultdict(int)
    position_vpip: dict[str, int] = defaultdict(int)
    position_pfr: dict[str, int] = defaultdict(int)
    position_net: dict[str, Decimal] = defaultdict(Decimal)

    for hand in materialized:
        contributions = hand.net_results
        by_player: dict[str, list[ImportedAction]] = defaultdict(list)
        for action in hand.actions:
            if action.street == "preflop":
                by_player[action.player_id].append(action)
        participants = [player_id] if player_id is not None else list(hand.players)
        for name in participants:
            if name not in hand.players:
                continue
            actions = by_player[name]
            vpip = any(action.action in {"call", "bet", "raise"} for action in actions)
            pfr = any(action.action == "raise" for action in actions)
            player_hands[name] += 1
            player_vpip[name] += int(vpip)
            player_pfr[name] += int(pfr)
            player_net[name] += contributions.get(name, Decimal("0"))
            position = hand.position_of(name)
            if position is not None:
                position_hands[position] += 1
                position_vpip[position] += int(vpip)
                position_pfr[position] += int(pfr)
                position_net[position] += contributions.get(name, Decimal("0"))

    player_rows = tuple(
        PlayerSummary(
            name,
            count,
            player_vpip[name],
            player_pfr[name],
            player_net[name],
            player_vpip[name] / count,
            player_pfr[name] / count,
        )
        for name, count in sorted(player_hands.items())
    )
    position_rows = tuple(
        PositionSummary(
            position,
            count,
            position_vpip[position],
            position_pfr[position],
            position_net[position],
            position_vpip[position] / count,
            position_pfr[position] / count,
        )
        for position, count in sorted(position_hands.items())
    )
    return HandHistorySummary(len(materialized), player_rows, position_rows)
