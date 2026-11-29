# POKER AI K7

Offline-first Texas Hold'em training, simulation, and post-session analysis project.

> **Current status:** core poker mathematics, equity/range analysis, decision evaluation, session statistics, no-limit simulation, tournament/ICM tools, and the first PokerStars hand-history importer are implemented. The complete automated regression suite is maintained in GitHub Actions.

## Scope

- Poker mathematics: pot odds, hand evaluation, exact and Monte Carlo equity, weighted ranges, and expected value.
- Offline decision analysis and hand review.
- Cash-game and multiway no-limit simulation.
- Sit & Go / multi-table tournament simulation, blind levels, antes, payout structures, and ICM.
- Offline import of PokerStars No-Limit Hold'em text hand histories.
- Post-session statistics and advanced hand analysis: VPIP, PFR, 3-bet/4-bet, c-bet, aggression and position summaries.
- G3 rule-based Leak Finder with configurable thresholds and explicit minimum-sample safeguards.
- G4 offline Poker Coach: prioritizes G3 findings and converts them into post-session study topics, drills, and progress checks.
- G5 offline Report Generator: combines E2 session performance and optional G4 coaching into Markdown reports, stake breakdowns, recent-session tables, and descriptive comparison of the latest two sessions.
- G6 offline Dashboard: builds a responsive, self-contained HTML dashboard with SVG bankroll and session-result charts, key metrics, stake/session tables, and optional coaching recommendations.
- H1 Training Table: adds a seeded offline table controller for 2–9 simulated agents, persistent stacks, single-hand/batch progression, reset and responsive HTML hand viewer.
- H2 Human vs AI: turn-based manual seat against 1–8 opponents, with no-limit actions, side pots, hidden opponent cards, and a localhost-only browser UI.
- H3 Strategic AI: seeded Monte Carlo equity and call-EV-informed opponent decisions, three computation levels, and SNG/MTT stage context for offline training.
- H4 Tournament Training: human-playable 2–9 player SNGs and 2–81 player MTTs, round-based AI-only parallel tables, table rebalancing, blind/ante levels, eliminations, payouts, localhost UI, and bounded ICM-aware calls at fields of nine or fewer (with documented pro-rata pot-allocation approximation).
- H5 Advanced Poker Intelligence: position-aware heuristic opening/continuation ranges, stack-depth push/fold at 12 BB or less, pooled opponent tendencies with a sample-size gate, and explainable AI decision history with offline Markdown review.
- H6 Poker Solver & Range Intelligence: heads-up weighted-range equity, board-texture classification, check/bet/call/fold EV comparison, pot-fraction sizing candidates, optional range-vs-range analysis and explicit model assumptions.
- H7 CFR Research & Conditional Ranges: vanilla CFR with average strategy on the fully enumerable Kuhn Poker toy game, plus heuristic postflop action-conditioned weighted ranges for sequential offline hand review. The CFR prototype is not a Hold'em solver.
- H8 Bounded Hold'em River CFR+: exact compatible weighted combo-pair enumeration, fixed five-card board, one bet size and a compact heads-up check/bet/fold/call tree; CFR+ regret clipping and linearly weighted average strategies. Explicitly river-only and not a full no-limit GTO solver.
- Performance: direct score-only hand evaluator for simulation hot paths, precomputed cumulative weighted-range sampling, and early CFR+ computation-budget checks. See [performance review](docs/PERFORMANCE.md).
- Future work: offline card recognition, behavioral analytics, richer opponent models, and desktop packaging.

## Safety and platform boundaries

This project is for training, simulation, and offline analysis. It must not capture or inspect a live PokerStars table, provide real-time assistance during play, overlay advice on a live poker client, automate bets, or interact with a poker client. Hand histories must be supplied as offline text exports by the user. Imported histories are private user data and must not be committed to the repository.

## Repository layout

```text
analysis/       hand-history import and post-session analysis
config/         application configuration
data/           local datasets (not committed)
docs/           development status and module documentation
engine/         poker rules, cards, equity, ranges, EV
reports/        generated reports (not committed)
simulation/     cash-game, no-limit, tournament and ICM simulation
tests/          unit and regression tests
training/       offline training controller, human-vs-AI engine, tournament session and localhost web apps
vision/         offline synthetic-table image processing
```

## Hand-history importer

The initial importer supports PokerStars text exports for No-Limit Hold'em. It extracts hand IDs, blind metadata, seats/stacks, button, hero cards, board streets, betting actions, uncalled returns, collected pots, total pot and rake. It can summarize VPIP/PFR, realized net results and statistics by table position.

See [the G1 import guide](docs/HAND_HISTORY_IMPORT.md), [G2 advanced analysis guide](docs/ADVANCED_HAND_ANALYSIS.md), [G3 Leak Finder guide](docs/LEAK_FINDER.md), and the implementations in [analysis/hand_history.py](analysis/hand_history.py), [analysis/advanced_hand_analysis.py](analysis/advanced_hand_analysis.py),  [G4 Poker Coach guide](docs/POKER_COACH.md), [G5 Report Generator guide](docs/POKER_REPORT.md), and [analysis/poker_report.py](analysis/poker_report.py). See the [G6 Dashboard guide](docs/DASHBOARD.md) and [dashboard generator](analysis/dashboard.py), plus the [H1 Training Table guide](docs/TRAINING_TABLE.md), [H2 Human vs AI guide](docs/HUMAN_VS_AI.md), [human-vs-AI engine](training/human_vs_ai.py), and [localhost web app](training/web_app.py), and the [H3 strategic AI guide](docs/AI_STRATEGY.md), [H4 tournament training guide](docs/TOURNAMENT_TRAINING.md), and [tournament session manager](training/tournament_session.py), [H5 Advanced AI guide](docs/ADVANCED_AI.md), and [offline decision review](training/decision_review.py), [H6 range solver guide](docs/RANGE_SOLVER.md), and [range solver engine](engine/solver.py), and [H7 CFR/conditional range guide](docs/CFR_AND_CONDITIONAL_RANGES.md), and [H8 Hold'em river CFR+ guide](docs/H8_RIVER_CFR.md) with [river solver engine](engine/cfr_holdem_river.py).

Performance profiling and the optional adaptive Monte Carlo mode are documented in [docs/PERFORMANCE.md](docs/PERFORMANCE.md); run `python benchmarks/benchmark_engine.py` for local timing measurements.

## Development and quality

All source changes are committed to GitHub. GitHub Actions runs the complete pytest regression suite on Python 3.12 for every push to the default branch. A module is marked verified only after the workflow completes successfully; test definitions alone are not evidence of passing tests.

## Contributions

Contributions should use focused branches and pull requests. Include tests for behavioral changes. Do not commit credentials, private hand histories, personal data, generated datasets, or trained model binaries.

## License

No license has been selected yet. Until one is added, standard copyright restrictions apply.
