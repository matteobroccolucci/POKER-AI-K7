# G5 — Offline Poker Report Generator

## Purpose and safety

G5 combines closed-session performance (E2) with an optional G4 coaching report into a structured report and Markdown text. It supports a chronological session table, stake breakdown, comparison of the latest two sessions, and optional study recommendations. It does not read raw hand-history files itself, connect to poker clients, inspect live tables, or automate betting.

## Usage

~~~python
from datetime import datetime, timezone
from decimal import Decimal

from analysis.performance import SessionPerformance
from analysis.poker_report import generate_poker_report

records = [
    SessionPerformance(
        session_id="session-001",
        stakes="NL10",
        hands_played=850,
        big_blind=Decimal("0.10"),
        profit_loss=Decimal("12.50"),
        total_buy_ins=Decimal("100"),
        duration_seconds=7200,
        ended_at=datetime(2026, 11, 20, 22, tzinfo=timezone.utc),
    ),
]
report = generate_poker_report(records, initial_bankroll=Decimal("500"))
print(report.markdown)
~~~

To include G4, pass its CoachReport using coach_report=.... The report.markdown property is a plain string that can be saved by the calling application; the module does not write files.

## Report sections

- Overall closed-session totals: hands, profit/loss, buy-ins, ROI, hourly profit and BB/100.
- Per-stakes breakdown with separate metrics.
- Chronological recent-session table, configurable with recent_sessions (default 10).
- Difference in realized profit/loss between the latest two sessions, when at least two exist.
- Optional G4 findings, study drills, progress checks and insufficient-sample notes.
- Structured PokerReport, SessionReportRow and SessionComparison objects are returned alongside Markdown.

## Interpretation and data requirements

- Input consists of SessionPerformance records; all records must use comparable monetary units/currency before aggregation. The model cannot infer currency from the amount.
- Session comparison is descriptive only. It does not adjust for stakes, duration, variance, opponents, rake or decision quality.
- BB/100 is withheld by E2 when the aggregate combines different big-blind values; per-stakes figures remain available when each group has one blind size.
- ROI and hourly rate are shown as n/d when their denominators are zero.
- Only closed-session summaries are accepted. Private raw hand histories should remain outside the public repository.
- Strictly offline: no live-table access, real-time advice, overlays or betting automation.
