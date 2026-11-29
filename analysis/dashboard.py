"""Self-contained offline HTML dashboard for post-session poker reports.

The dashboard is a static artifact: no server, external assets, JavaScript,
telemetry, poker-client integration, or live-play assistance is used.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from html import escape

from analysis.poker_report import PokerReport


def _money(value: Decimal | None) -> str:
    return "n/d" if value is None else format(value, ".2f")


def _rate(value: Decimal | None, suffix: str = "") -> str:
    return "n/d" if value is None else f"{value:.2f}{suffix}"


def _svg_line_chart(title: str, values: tuple[Decimal, ...], labels: tuple[str, ...]) -> str:
    """Render a compact SVG line chart using Decimal scaling for large values."""
    width, height, left, right, top, bottom = 720, 230, 58, 18, 24, 42
    plot_w, plot_h = width - left - right, height - top - bottom
    if not values:
        return (
            f'<section class="panel"><h2>{escape(title)}</h2>'
            '<p class="empty">Dati non disponibili.</p></section>'
        )
    low, high = min(values), max(values)
    span = high - low
    if span == 0:
        span = Decimal("1")
    points = []
    for index, value in enumerate(values):
        x = left + (plot_w * index / max(1, len(values) - 1))
        y_ratio = float((value - low) / span)
        y = top + plot_h * (1 - y_ratio)
        points.append((x, y))
    polyline = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    circles = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4"><title>'
        f'{escape(labels[index])}: {escape(_money(values[index]))}'
        '</title></circle>'
        for index, (x, y) in enumerate(points)
    )
    first_label = escape(labels[0])
    last_label = escape(labels[-1])
    return (
        f'<section class="panel"><h2>{escape(title)}</h2>'
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">'
        f'<line x1="{left}" y1="{top + plot_h}" x2="{width-right}" y2="{top + plot_h}" class="axis"/>'
        f'<polyline points="{polyline}" class="trend"/>{circles}'
        f'<text x="{left}" y="{height-12}" class="axis-label">{first_label}</text>'
        f'<text x="{width-right}" y="{height-12}" text-anchor="end" class="axis-label">{last_label}</text>'
        '</svg></section>'
    )


def _svg_bar_chart(title: str, values: tuple[Decimal, ...], labels: tuple[str, ...]) -> str:
    """Render positive and negative session results as a static SVG bar chart."""
    width, height, left, right, top, bottom = 720, 250, 58, 18, 24, 48
    plot_w, plot_h = width - left - right, height - top - bottom
    if not values:
        return (
            f'<section class="panel"><h2>{escape(title)}</h2>'
            '<p class="empty">Dati non disponibili.</p></section>'
        )
    low, high = min(Decimal("0"), min(values)), max(Decimal("0"), max(values))
    span = high - low or Decimal("1")
    zero_y = top + plot_h * float(high / span)
    slot = plot_w / len(values)
    bar_w = max(2.0, min(34.0, slot * 0.62))
    bars = []
    for index, value in enumerate(values):
        x = left + slot * index + (slot - bar_w) / 2
        value_y = top + plot_h * float((high - value) / span)
        y = min(zero_y, value_y)
        bar_h = max(1.0, abs(zero_y - value_y))
        label = escape(labels[index])
        bars.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{bar_h:.1f}" class="bar">'
            f'<title>{label}: {escape(_money(value))}</title></rect>'
        )
    return (
        f'<section class="panel"><h2>{escape(title)}</h2>'
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">'
        f'<line x1="{left}" y1="{zero_y:.1f}" x2="{width-right}" y2="{zero_y:.1f}" class="axis"/>'
        f'{"".join(bars)}'
        f'<text x="{left}" y="{height-12}" class="axis-label">{escape(labels[0])}</text>'
        f'<text x="{width-right}" y="{height-12}" text-anchor="end" class="axis-label">{escape(labels[-1])}</text>'
        '</svg></section>'
    )


def build_dashboard_html(report: PokerReport) -> str:
    """Build a responsive, self-contained HTML dashboard from a G5 report."""
    if not isinstance(report, PokerReport):
        raise TypeError("report must be a PokerReport")

    performance = report.performance
    metrics = (
        ("Profit/Loss", _money(performance.total_profit_loss)),
        ("Bankroll finale", _money(performance.bankroll_curve[-1].bankroll)
         if performance.bankroll_curve else "n/d"),
        ("ROI", _rate(performance.roi_percent, "%")),
        ("Profitto/ora", _money(performance.profit_per_hour)),
        ("BB/100", _rate(performance.bb_per_100)),
        ("Mani analizzate", str(performance.total_hands)),
    )
    metric_cards = "".join(
        f'<article class="metric"><span>{escape(label)}</span><strong>{escape(value)}</strong></article>'
        for label, value in metrics
    )

    bankroll = performance.bankroll_curve
    bankroll_chart = _svg_line_chart(
        "Andamento bankroll",
        tuple(point.bankroll for point in bankroll),
        tuple(point.ended_at.strftime("%d/%m/%y") for point in bankroll),
    )
    session_chart = _svg_bar_chart(
        "Profit/Loss per sessione",
        tuple(item.profit_loss for item in report.sessions),
        tuple(item.ended_at.strftime("%d/%m") for item in report.sessions),
    )

    stake_rows = "".join(
        "<tr>"
        f"<td>{escape(item.stakes)}</td><td>{item.sessions}</td><td>{item.hands_played}</td>"
        f"<td>{escape(_money(item.profit_loss))}</td>"
        f"<td>{escape(_rate(item.roi_percent, '%'))}</td>"
        f"<td>{escape(_rate(item.bb_per_100))}</td>"
        "</tr>"
        for item in performance.by_stakes
    ) or '<tr><td colspan="6" class="empty">Nessun dato per limite.</td></tr>'

    session_rows = "".join(
        "<tr>"
        f"<td>{escape(item.ended_at.strftime('%d/%m/%Y %H:%M'))}</td>"
        f"<td>{escape(item.session_id)}</td><td>{escape(item.stakes)}</td>"
        f"<td>{item.hands_played}</td><td>{escape(_money(item.profit_loss))}</td>"
        f"<td>{escape(_rate(item.bb_per_100))}</td></tr>"
        for item in report.sessions
    ) or '<tr><td colspan="6" class="empty">Nessuna sessione disponibile.</td></tr>'

    coach_html = '<p class="empty">Report coaching non fornito.</p>'
    if report.coach_report is not None:
        coach = report.coach_report
        recommendations = "".join(
            "<li>"
            f"<strong>{escape(item.title)}</strong> — {escape(item.subject)} "
            f"<span class=\"tag\">{escape(item.priority)}</span>"
            f"<p>{escape(item.study_focus)}</p><p><b>Esercizio:</b> {escape(item.exercise)}</p>"
            f"<p><b>Verifica:</b> {escape(item.progress_check)}</p>"
            "</li>"
            for item in coach.recommendations
        ) or "<li>Nessuna raccomandazione disponibile.</li>"
        insufficient = "".join(
            f"<li>{escape(item)}</li>" for item in coach.insufficient_sample
        )
        coach_html = (
            f"<p>{escape(coach.summary)}</p>"
            f'<p class="muted">Mani: {coach.hands_analyzed} · Segnali: {coach.findings_count} · '
            f"Priorità alte: {coach.high_priority_count}</p>"
            f"<ol>{recommendations}</ol>"
            f"<ul>{insufficient}</ul>"
        )

    generated = datetime.now().astimezone().strftime("%d/%m/%Y %H:%M %Z")
    return f"""<!doctype html>
<html lang="it">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Poker AI K7 — Dashboard</title>
<style>
:root {{ color-scheme: light; font-family: Inter, system-ui, sans-serif; background:#f4f6fa; color:#172033; }}
body {{ margin:0; }} main {{ max-width:1180px; margin:auto; padding:28px 20px 48px; }}
header {{ margin-bottom:22px; }} h1 {{ margin:0 0 6px; font-size:clamp(1.7rem,4vw,2.4rem); }}
h2 {{ font-size:1.05rem; margin:0 0 16px; }} .muted,.empty {{ color:#64748b; }}
.metrics {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:12px; margin:20px 0; }}
.metric,.panel {{ background:white; border:1px solid #e3e8f0; border-radius:14px; padding:18px; }}
.metric span {{ display:block; color:#64748b; font-size:.85rem; margin-bottom:8px; }}
.metric strong {{ font-size:1.45rem; overflow-wrap:anywhere; }}
.charts {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,440px),1fr)); gap:14px; margin-bottom:14px; }}
svg {{ width:100%; height:auto; overflow:visible; }} .axis {{ stroke:#94a3b8; stroke-width:1; }}
.axis-label {{ fill:#64748b; font-size:11px; }} .trend {{ fill:none; stroke:#2563eb; stroke-width:3; stroke-linejoin:round; stroke-linecap:round; }}
circle {{ fill:#2563eb; }} .bar {{ fill:#0f766e; opacity:.85; }}
.panel {{ margin-bottom:14px; overflow-x:auto; }} table {{ border-collapse:collapse; width:100%; font-size:.9rem; }}
th,td {{ text-align:left; padding:10px 9px; border-bottom:1px solid #edf0f5; white-space:nowrap; }}
th {{ color:#64748b; font-weight:600; }} li {{ margin:12px 0; }} li p {{ margin:6px 0; color:#475569; white-space:normal; }}
.tag {{ font-size:.75rem; background:#eef2ff; color:#3730a3; border-radius:20px; padding:3px 8px; }}
footer {{ color:#64748b; font-size:.8rem; margin-top:20px; }}
@media(max-width:600px) {{ main {{ padding:20px 12px 32px; }} .metric strong {{ font-size:1.2rem; }} }}
</style>
</head>
<body><main>
<header><h1>Poker AI K7</h1><p class="muted">Dashboard di analisi post-sessione · Generata il {escape(generated)}</p></header>
<section class="metrics" aria-label="Indicatori principali">{metric_cards}</section>
<div class="charts">{bankroll_chart}{session_chart}</div>
<section class="panel"><h2>Performance per limite</h2>
<table><thead><tr><th>Limite</th><th>Sessioni</th><th>Mani</th><th>Profit/Loss</th><th>ROI</th><th>BB/100</th></tr></thead>
<tbody>{stake_rows}</tbody></table></section>
<section class="panel"><h2>Sessioni</h2>
<table><thead><tr><th>Data</th><th>ID</th><th>Limite</th><th>Mani</th><th>Profit/Loss</th><th>BB/100</th></tr></thead>
<tbody>{session_rows}</tbody></table></section>
<section class="panel"><h2>Coaching e aree di studio</h2>{coach_html}</section>
<footer>Report statico e offline. Nessun accesso a tavoli live, nessun suggerimento durante il gioco e nessuna automazione di puntate. Gli importi mantengono l'unità monetaria dei dati sorgente.</footer>
</main></body></html>"""
