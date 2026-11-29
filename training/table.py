"""Offline training-table controller and self-contained HTML hand viewer.

This module runs only the repository's local simulator. It has no connection
to poker clients, live tables, external services, or real-money accounts.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from html import escape
from typing import Sequence

from simulation.holdem import HandResult, PlayerSpec, TableSimulator


@dataclass(frozen=True)
class TrainingSeat:
    player_id: str
    profile: str
    stack: Decimal
    starting_stack: Decimal


@dataclass(frozen=True)
class TrainingTableSnapshot:
    hands_played: int
    seats: tuple[TrainingSeat, ...]
    last_hand: HandResult | None
    is_finished: bool


class TrainingTable:
    """Manage a seeded sequence of offline simulated hands."""

    def __init__(
        self,
        players: Sequence[PlayerSpec],
        *,
        small_blind: Decimal | int | float | str = "0.5",
        big_blind: Decimal | int | float | str = "1",
        seed: int | None = None,
    ) -> None:
        if not isinstance(players, Sequence) or isinstance(players, (str, bytes)):
            raise TypeError("players must be a sequence of PlayerSpec objects")
        specs = tuple(players)
        if not 2 <= len(specs) <= 9:
            raise ValueError("a training table requires between 2 and 9 players")
        if any(not isinstance(player, PlayerSpec) for player in specs):
            raise TypeError("all players must be PlayerSpec objects")
        if len({player.player_id for player in specs}) != len(specs):
            raise ValueError("player_id values must be unique")
        if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
            raise TypeError("seed must be an integer or None")
        for name, value in (("small_blind", small_blind), ("big_blind", big_blind)):
            if isinstance(value, bool):
                raise TypeError(f"{name} must be a decimal amount")
            try:
                amount = Decimal(str(value))
            except (InvalidOperation, ValueError):
                raise ValueError(f"{name} must be a valid decimal amount") from None
            if not amount.is_finite() or amount <= 0:
                raise ValueError(f"{name} must be finite and positive")
        if Decimal(str(small_blind)) > Decimal(str(big_blind)):
            raise ValueError("small_blind cannot exceed big_blind")
        self._specs = specs
        self._small_blind = small_blind
        self._big_blind = big_blind
        self._seed = seed
        self._simulator = TableSimulator(
            specs, small_blind=small_blind, big_blind=big_blind, seed=seed
        )
        self._hands_played = 0
        self._last_hand: HandResult | None = None

    @property
    def hands_played(self) -> int:
        return self._hands_played

    @property
    def last_hand(self) -> HandResult | None:
        return self._last_hand

    def snapshot(self) -> TrainingTableSnapshot:
        stacks = self._simulator.stacks
        seats = tuple(
            TrainingSeat(
                player_id=spec.player_id,
                profile=spec.profile,
                stack=stacks[spec.player_id],
                starting_stack=spec.stack,
            )
            for spec in self._specs
        )
        return TrainingTableSnapshot(
            hands_played=self._hands_played,
            seats=seats,
            last_hand=self._last_hand,
            is_finished=sum(stack > 0 for stack in stacks.values()) < 2,
        )

    def play_next_hand(self) -> HandResult:
        """Play one hand; raise RuntimeError when fewer than two stacks remain."""
        if self.snapshot().is_finished:
            raise RuntimeError("training table is finished: fewer than two active players")
        result = self._simulator.play_hand()
        self._hands_played += 1
        self._last_hand = result
        return result

    def play_hands(self, count: int) -> tuple[HandResult, ...]:
        """Play up to count hands, stopping early when the table is finished."""
        if isinstance(count, bool) or not isinstance(count, int):
            raise TypeError("count must be an integer")
        if count < 0:
            raise ValueError("count must be non-negative")
        if count > 10_000:
            raise ValueError("count cannot exceed 10000 hands per batch")
        results = []
        for _ in range(count):
            if self.snapshot().is_finished:
                break
            results.append(self.play_next_hand())
        return tuple(results)

    def reset(self) -> TrainingTableSnapshot:
        """Restart with original stacks and seed, reproducing the same sequence."""
        self._simulator = TableSimulator(
            self._specs,
            small_blind=self._small_blind,
            big_blind=self._big_blind,
            seed=self._seed,
        )
        self._hands_played = 0
        self._last_hand = None
        return self.snapshot()


def render_training_table_html(snapshot: TrainingTableSnapshot) -> str:
    """Render a completed training-table snapshot as safe, standalone HTML."""
    if not isinstance(snapshot, TrainingTableSnapshot):
        raise TypeError("snapshot must be a TrainingTableSnapshot")

    seats_html = []
    outcomes = {}
    if snapshot.last_hand is not None:
        outcomes = {item.player_id: item for item in snapshot.last_hand.players}

    for seat in snapshot.seats:
        outcome = outcomes.get(seat.player_id)
        if outcome is None:
            cards = "—"
            result = "In attesa della prima mano"
            net = "—"
        elif snapshot.last_hand and snapshot.last_hand.showdown and not outcome.folded:
            cards = " ".join(escape(str(card)) for card in outcome.hole_cards)
            result = "Fold" if outcome.folded else (
                "Vincitore" if outcome.payout > 0 else "Showdown"
            )
            net = f"{outcome.net:+.2f}"
        else:
            cards = "🂠 🂠"
            result = "Fold" if outcome.folded else "Mano conclusa"
            net = f"{outcome.net:+.2f}"
        seats_html.append(
            '<article class="seat">'
            f'<h3>{escape(seat.player_id)}</h3>'
            f'<p class="profile">{escape(seat.profile)}</p>'
            f'<div class="cards">{cards}</div>'
            f'<p>Stack: <strong>{escape(format(seat.stack, ".2f"))}</strong></p>'
            f'<p>{escape(result)} · Netto: {escape(net)}</p>'
            '</article>'
        )

    if snapshot.last_hand is None:
        board = '<span class="muted">Premi “Gioca mano” per iniziare</span>'
        pot = "0.00"
        actions = '<li>Nessuna azione ancora registrata.</li>'
        hand_label = "Nessuna mano giocata"
    else:
        hand = snapshot.last_hand
        board = " ".join(escape(str(card)) for card in hand.board) or "Board non distribuito"
        pot = format(hand.pot, ".2f")
        actions = "".join(
            f'<li><b>{escape(item.player_id)}</b> · {escape(item.street)} · '
            f'{escape(item.action)} · {escape(format(item.amount, ".2f"))}</li>'
            for item in hand.actions
        ) or "<li>Nessuna azione registrata.</li>"
        hand_label = f"Mano #{hand.hand_id} · " + (
            "Showdown" if hand.showdown else "Vittoria senza showdown"
        )

    state = "Terminato" if snapshot.is_finished else "In corso"
    return f"""<!doctype html>
<html lang="it"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Poker AI K7 — Training Table</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#101b1a;color:#f1f5f2;font-family:system-ui,sans-serif}}
main{{max-width:1100px;margin:auto;padding:24px}}header{{display:flex;justify-content:space-between;gap:12px;align-items:center;flex-wrap:wrap}}
h1{{font-size:clamp(1.5rem,4vw,2.2rem);margin:0}}.muted,.profile{{color:#a7bbb2}}
.table{{margin:24px 0;padding:24px;border:8px solid #6b4329;border-radius:28px;background:radial-gradient(ellipse,#18734e,#0c4935);min-height:180px;text-align:center;display:grid;place-content:center;gap:12px}}
.board{{font-size:clamp(1.4rem,4vw,2.3rem);letter-spacing:8px;background:#e8eee8;color:#14231d;border-radius:12px;padding:12px 22px;min-width:220px}}
.pot{{font-weight:700}}.seats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}}
.seat,.panel{{background:#1b2926;border:1px solid #34463f;border-radius:14px;padding:16px}}.seat h3{{margin:0}}.seat p{{margin:8px 0}}.cards{{font-size:1.5rem;letter-spacing:3px;color:#f8e6b4;margin:12px 0}}
.actions{{columns:2;column-gap:28px}}li{{margin:6px 0;break-inside:avoid}}.status{{border-radius:20px;background:#263b32;padding:6px 12px}}footer{{margin-top:24px;color:#a7bbb2;font-size:.85rem}}
@media(max-width:600px){{main{{padding:16px}}.actions{{columns:1}}}}
</style></head><body><main>
<header><div><h1>Poker AI K7</h1><p class="muted">Tavolo di allenamento · simulazione offline</p></div>
<span class="status">{escape(state)} · {snapshot.hands_played} mani</span></header>
<section class="table"><div>{escape(hand_label)}</div><div class="board">{board}</div>
<div class="pot">Piatto: {escape(pot)}</div></section>
<section class="seats" aria-label="Giocatori">{''.join(seats_html)}</section>
<section class="panel"><h2>Azioni dell’ultima mano</h2><ol class="actions">{actions}</ol></section>
<footer>Ambiente simulato con agenti automatici. Nessun collegamento a PokerStars o ad altri client, nessuna assistenza durante il gioco reale e nessuna automazione di puntate.</footer>
</main></body></html>"""
