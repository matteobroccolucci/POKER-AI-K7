# G3 — Leak Finder

## Purpose and safety

G3 converts the descriptive metrics produced by G2 into configurable, rule-based review signals. A finding is a prompt to inspect hands, not proof of a strategic mistake, an opponent exploit, or money lost. The module is strictly offline and does not connect to poker clients, inspect live tables, or automate decisions.

## Usage

```python
from pathlib import Path

from analysis.hand_history import import_pokerstars_text
from analysis.advanced_hand_analysis import analyze_hand_histories
from analysis.leak_finder import LeakThresholds, find_leaks

history = Path("my_hand_history.txt").read_text(encoding="utf-8")
g2 = analyze_hand_histories(import_pokerstars_text(history).hands)
report = find_leaks(g2, thresholds=LeakThresholds())

for finding in report.findings:
    print(
        finding.severity, finding.subject, finding.code,
        finding.observed, finding.numerator, finding.opportunities,
        finding.recommendation,
    )

print(report.insufficient_sample)
```

## Initial heuristic checks

- Preflop loose-passive signal: VPIP above 35%, PFR below 15%, gap at least 15 percentage points, and at least 100 observed hands.
- Low 3-bet frequency: below 3%, with at least 30 recorded opportunities.
- High fold-to-3-bet: above 70%, with at least 30 recorded opportunities.
- Low flop c-bet: below 40%, with at least 30 recorded opportunities.
- High flop c-bet: above 85%, with at least 30 recorded opportunities.
- High fold-to-flop-c-bet: above 65%, with at least 30 recorded responses.
- Low postflop aggression frequency: below 25%, with at least 30 recorded postflop decisions.

Thresholds are configurable through LeakThresholds. They are initial screening defaults, not universal poker strategy targets. Position-level checks are reported separately and require the configured minimum number of hands in that position.

## Output

- LeakFinding: code, player or position, scope, metric, observed rate, numerator, denominator, threshold, severity, explanation and review recommendation.
- LeakReport: number of analyzed subjects, deterministically ordered findings, insufficient-sample notes and the thresholds used.
- Severity is a heuristic priority for review only. It is not a confidence interval, statistical significance test, or estimate of expected-value loss.

## Sample safeguards and limitations

- Rates with too few observations are suppressed and listed under insufficient_sample.
- Zero-opportunity rates are not treated as 0%.
- Findings only use fields available in G2; no rake-adjusted EV, all-in EV, card strength, board texture, opponent ranges, or decision-level counterfactual is inferred.
- Cold-call counts are not converted into a rate because G2 does not yet expose a reliable cold-call opportunity denominator.
- Net winnings/losses are not used to declare a leak: realized results alone do not establish decision quality.
- PokerStars No-Limit Hold'em hand-history exports only; offline post-session analysis.