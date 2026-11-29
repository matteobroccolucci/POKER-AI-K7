# G4 — Offline Poker Coach

## Purpose and safety

G4 converts G2 descriptive statistics and G3 heuristic findings into a prioritized post-session study plan. It is a rule-based coaching layer, not a trained AI model. It does not connect to poker clients, inspect live tables, provide real-time decisions, or automate betting.

## Usage

```python
from pathlib import Path
from analysis.hand_history import import_pokerstars_text
from analysis.advanced_hand_analysis import analyze_hand_histories
from analysis.leak_finder import find_leaks
from analysis.poker_coach import build_coaching_report

text = Path("my_hand_history.txt").read_text(encoding="utf-8")
g2 = analyze_hand_histories(import_pokerstars_text(text).hands)
g3 = find_leaks(g2)
coach = build_coaching_report(g2, g3)
print(coach.summary)
for item in coach.recommendations:
    print(item.priority, item.subject, item.title)
    print(item.evidence, item.study_focus, item.exercise, item.progress_check)
```

## Output

- `CoachReport`: analyzed hand count, subjects, number of G3 findings, high-priority count, bounded recommendations, sample limitations, and a concise summary.
- `StudyRecommendation`: original finding code, player/position scope, heuristic priority, observed evidence and threshold, study focus, offline exercise, and a suggested progress check.
- Recommendations map the seven G3 signal types and retain G3 ordering. `max_recommendations` defaults to 5 and can be set to zero or a larger integer.
- A report with insufficient sample explicitly asks for more observations. No findings does not certify that the player's strategy is leak-free.
- The coach verifies that every finding refers to a player or position present in the supplied G2 analysis, preventing accidental use of stale or mismatched reports.

## Interpretation limits

- G4 only reorganizes G2/G3 evidence; it does not inspect individual cards or reconstruct missing actions.
- Thresholds are heuristic screening defaults, not universal strategic targets.
- Drills are study prompts, not prescriptions for live decisions. Review them against the player's game format, stakes, stack depths, rake, and trusted strategic material.
- No monetary loss, win-rate improvement, statistical significance, or causal effect is estimated.
- Use only user-supplied offline hand-history exports. Never commit private histories to the repository.
