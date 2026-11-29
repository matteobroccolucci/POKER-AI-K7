"""Offline Markdown reporting for post-session poker performance.

The generator consumes user-supplied session summaries and optional G4 coach
output. It never reads private hand-history files or connects to poker clients.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Iterable

from analysis.performance import PerformanceReport, SessionPerformance, analyze_performance
from analysis.poker_coach import CoachReport


@dataclass(frozen=True)
class SessionReportRow:
    session_id: str
    ended_at: datetime
    stakes: str
    hands_played: int
    profit_loss: Decimal
    roi_percent: Decimal | None
    profit_per_hour: Decimal | None
    bb_per_100: Decimal | None


@dataclass(frozen=True)
class SessionComparison:
    latest_session_id: str
    previous_session_id: str
    latest_profit: Decimal
    previous_profit: Decimal
    profit_change: Decimal


@dataclass(frozen=True)
class PokerReport:
    performance: PerformanceReport
    sessions: tuple[SessionReportRow, ...]
    comparison: SessionComparison | None
    coach_report: CoachReport | None
    markdown: str


def _fmt_money(value: Decimal | None) -> str:
    return "n/d" if value is None else format(value, ".2f")


def _fmt_percent(value: Decimal | None) -> str:
    return "n/d" if value is None else f"{value:.2f}%"


def _fmt_rate(value: Decimal | None) -> str:
    return "n/d" if value is None else f"{value:.2f}"


def _session_row(item: SessionPerformance) -> SessionReportRow:
    roi = item.profit_loss * Decimal("100") / item.total_buy_ins if item.total_buy_ins else None
    hourly = (
        item.profit_loss * Decimal("3600") / Decimal(str(item.duration_seconds))
        if item.duration_seconds > 0 else None
    )
    bb_rate = (
        item.profit_loss / item.big_blind * Decimal("100") / item.hands_played
        if item.hands_played > 0 else None
    )
    return SessionReportRow(
        session_id=item.session_id, ended_at=item.ended_at, stakes=item.stakes,
        hands_played=item.hands_played, profit_loss=item.profit_loss,
        roi_percent=roi, profit_per_hour=hourly, bb_per_100=bb_rate,
    )


def _comparison(rows: tuple[SessionReportRow, ...]) -> SessionComparison | None:
    if len(rows) < 2:
        return None
    previous, latest = rows[-2], rows[-1]
    return SessionComparison(
        latest_session_id=latest.session_id,
        previous_session_id=previous.session_id,
        latest_profit=latest.profit_loss,
        previous_profit=previous.profit_loss,
        profit_change=latest.profit_loss - previous.profit_loss,
    )


def _render_markdown(performance, rows, comparison, coach_report, recent_sessions: int) -> str:
    lines = [
        "# Poker AI K7 — Report post-session", "",
        "## Riepilogo performance", "",
        "| Indicatore | Risultato |", "|---|---:|",
        f"| Sessioni chiuse | {performance.sessions} |",
        f"| Mani analizzate | {performance.total_hands} |",
        f"| Profit/Loss | {_fmt_money(performance.total_profit_loss)} |",
        f"| Buy-in complessivi | {_fmt_money(performance.total_buy_ins)} |",
        f"| ROI | {_fmt_percent(performance.roi_percent)} |",
        f"| Profitto/ora | {_fmt_money(performance.profit_per_hour)} |",
        f"| BB/100 | {_fmt_rate(performance.bb_per_100)} |", "",
        "Gli importi sono espressi nell'unità monetaria dei dati inseriti. "
        "Aggrega soltanto sessioni con valuta comparabile.", "",
        "## Risultati per limite", "",
        "| Limite | Sessioni | Mani | Profit/Loss | ROI | BB/100 | Profitto/ora |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    if performance.by_stakes:
        for item in performance.by_stakes:
            lines.append(
                f"| {item.stakes} | {item.sessions} | {item.hands_played} | "
                f"{_fmt_money(item.profit_loss)} | {_fmt_percent(item.roi_percent)} | "
                f"{_fmt_rate(item.bb_per_100)} | {_fmt_money(item.profit_per_hour)} |"
            )
    else:
        lines.append("| n/d | 0 | 0 | n/d | n/d | n/d | n/d |")

    lines.extend(["", "## Andamento sessioni recenti", ""])
    if rows:
        lines.extend([
            "| Data/ora | ID | Limite | Mani | Profit/Loss | ROI | BB/100 |",
            "|---|---|---|---:|---:|---:|---:|",
        ])
        for item in rows[-recent_sessions:]:
            lines.append(
                f"| {item.ended_at.isoformat()} | {item.session_id} | {item.stakes} | "
                f"{item.hands_played} | {_fmt_money(item.profit_loss)} | "
                f"{_fmt_percent(item.roi_percent)} | {_fmt_rate(item.bb_per_100)} |"
            )
    else:
        lines.append("Nessuna sessione disponibile.")

    lines.extend(["", "## Confronto ultime due sessioni", ""])
    if comparison is None:
        lines.append("Servono almeno due sessioni per effettuare un confronto.")
    else:
        lines.extend([
            f"- Sessione precedente: **{comparison.previous_session_id}** "
            f"({_fmt_money(comparison.previous_profit)}).",
            f"- Ultima sessione: **{comparison.latest_session_id}** "
            f"({_fmt_money(comparison.latest_profit)}).",
            f"- Variazione del risultato: **{_fmt_money(comparison.profit_change)}**.",
            "",
            "Il confronto riguarda il solo risultato monetario; non dimostra "
            "un miglioramento o peggioramento della qualità decisionale.",
        ])

    lines.extend(["", "## Coaching e aree di studio", ""])
    if coach_report is None:
        lines.append("Report G4 non fornito.")
    else:
        lines.extend([
            coach_report.summary, "",
            f"- Mani analizzate da G2: {coach_report.hands_analyzed}",
            f"- Segnali G3: {coach_report.findings_count}",
            f"- Priorità alte: {coach_report.high_priority_count}",
        ])
        for index, item in enumerate(coach_report.recommendations, start=1):
            lines.extend([
                "", f"### {index}. {item.title} — {item.subject} ({item.scope})",
                f"- Priorità: {item.priority}",
                f"- Evidenza: {item.evidence}",
                f"- Focus: {item.study_focus}",
                f"- Esercizio: {item.exercise}",
                f"- Verifica: {item.progress_check}",
            ])
        if coach_report.insufficient_sample:
            lines.extend(["", "### Dati insufficienti"])
            lines.extend(f"- {entry}" for entry in coach_report.insufficient_sample)

    lines.extend([
        "", "## Note metodologiche", "",
        "- Report generato da statistiche aggregate di sessioni chiuse e, se "
        "fornito, dal report di coaching G4.",
        "- BB/100 viene mostrato solo quando il big blind è definito e il "
        "denominatore di mani è positivo.",
        "- ROI e profitto/ora sono n/d quando manca il denominatore.",
        "- Il confronto tra le ultime due sessioni non corregge per limite, "
        "durata, varianza o qualità degli avversari.",
        "- Analisi esclusivamente offline. Nessuna lettura di tavoli live, "
        "consulenza in tempo reale o automazione di puntate.", "",
    ])
    return "\n".join(lines)


def generate_poker_report(
    records: Iterable[SessionPerformance],
    initial_bankroll: Decimal | int | float | str,
    *,
    coach_report: CoachReport | None = None,
    recent_sessions: int = 10,
) -> PokerReport:
    """Build a structured and Markdown report from closed offline sessions."""
    if isinstance(recent_sessions, bool) or not isinstance(recent_sessions, int):
        raise TypeError("recent_sessions must be an integer")
    if recent_sessions < 1:
        raise ValueError("recent_sessions must be positive")
    if coach_report is not None and not isinstance(coach_report, CoachReport):
        raise TypeError("coach_report must be a CoachReport or None")
    if isinstance(records, (str, bytes)):
        raise TypeError("records must be an iterable of SessionPerformance objects")
    try:
        items = tuple(records)
    except TypeError:
        raise TypeError("records must be an iterable of SessionPerformance objects") from None
    if any(not isinstance(item, SessionPerformance) for item in items):
        raise TypeError("all records must be SessionPerformance objects")

    performance = analyze_performance(items, initial_bankroll)
    ordered = tuple(sorted(items, key=lambda item: (item.ended_at, item.session_id)))
    rows = tuple(_session_row(item) for item in ordered)
    comparison = _comparison(rows)
    markdown = _render_markdown(performance, rows, comparison, coach_report, recent_sessions)
    return PokerReport(
        performance=performance, sessions=rows, comparison=comparison,
        coach_report=coach_report, markdown=markdown,
    )
