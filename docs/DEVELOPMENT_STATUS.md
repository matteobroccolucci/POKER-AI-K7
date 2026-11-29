# Development status

## Verified in this repository

- Repository scaffold and Python packaging metadata: committed.
- A1 Pot Odds Engine: reviewed and hardened against numeric conversion and arithmetic overflow; focused edge-case tests added.
- A2 Card Engine: reviewed; card/suit/seed validation hardened; empty-deck draw now raises a clear ValueError; edge-case regression tests added.
- A3 Hand Evaluator: reviewed across all ten categories, kicker ordering, wheel straights, multi-combination best-five selection, and showdown ties; expanded regression tests added. No scoring defect found in the reviewed implementation.
- B1 Equity Engine: exact runout enumeration against one or more fully known opponent hands; returns win/tie/loss counts, probabilities, and expected pot share. Includes a configurable runout safety limit.
- B2 Monte Carlo Engine: seeded random dealing against 1–9 unknown opponents; estimates win/tie/loss frequencies and pot-share equity, with online variance, standard error, and configurable normal-approximation confidence interval. Iteration count is bounded.
- C1 Range Engine: weighted two-card combinations, expansion of standard pair/suited/offsuit/any-suitedness notation and plus ranges, comma-separated range parsing with optional weights, and card-blocker filtering.
- C2 Range-vs-Range Equity: Monte Carlo heads-up equity between two weighted ranges. Compatible combo pairs are sampled proportionally to the product of their weights; board blockers are applied before pairing, ties split the pot, and results include win/tie/loss frequencies, standard error, and a confidence interval.
- C3 EV Engine: incremental EV for fold, call, and raise decisions; supports fold equity, called equity, percentage rake and rake caps, break-even equity, numeric validation, and EV-based action ranking. Raise EV uses a simplified equal-effective-raise model.
- D1 Decision Engine: integrates weighted range-vs-range equity with pot odds and fold/call/optional-raise EV; returns a seeded equity estimate, confidence interval, required equity, candidate EVs, and an EV-ranked recommendation. The raise model retains the documented equal-effective-raise assumption.
- D2 Decision History & Hand Review: immutable per-hand decision records, duplicate-safe in-memory history, street-filtered summaries, realized net results, selected and best modeled EV, action counts, recommendation adherence, and decision-regret aggregation. Review is offline and does not connect to or inspect live poker tables.
- E1 Session Manager: offline session lifecycle, cash-game/stakes labels, buy-ins and rebuys, cash-outs, session profit/loss, duration, hourly rate, and bankroll accounting using Decimal monetary values. Active buy-ins reduce available bankroll; only closed sessions contribute realized profit/loss.
- E2 Statistics & Performance: post-session profit/loss, ROI, profit per hour, BB/100, per-stake breakdowns, and chronological bankroll curve. BB/100 is withheld when stakes or big-blind values are mixed, avoiding misleading cross-limit aggregation.
- F1 Hold'em Simulator: reproducible offline multiway hands for 2–9 profile-driven agents; seeded dealing, blinds, street progression, fold/check/call/bet decisions, showdown evaluation, split pots, persistent stacks, and chip-conservation tests.
- F2 Advanced Betting Engine: no-limit bets and multiple raises, minimum-raise sizing, short all-in raises, raise-reopening tracking, layered side pots, and per-player antes. Rake and live-site integration remain out of scope.
- F3 Tournament Engine: offline Sit & Go and multi-table tournament orchestration for 2–81 agents, balanced tables of 2–9 players, scheduled blind/ante levels, elimination tracking, simultaneous-bust ordering, configurable prize-pool payouts, and exact ICM expected payouts using subset dynamic programming (up to 18 remaining players).
- G1 Hand History Importer: offline PokerStars No-Limit Hold'em text parser. Extracts hand IDs, blind metadata, seats/stacks, button, hero cards, board streets, betting actions, uncalled returns, main/side-pot collections, total pot and rake. Adds strict/lenient import modes and player/position summaries for VPIP, PFR and realized net results. No live client access or in-game assistance.
- G2 Advanced Hand Analysis: offline player and position analytics for VPIP, PFR, 3-bet, 4-bet, fold to 3-bet, cold calls, flop/turn/river continuation bets, fold to continuation bets, postflop aggression factor/frequency, and street-level action counts. Every rate exposes its numerator and opportunity denominator; zero-opportunity rates are null rather than misleading zeroes. Player filtering retains the full action sequence to establish context. Metrics are limited to explicitly recorded actions; no live assistance or inferred decisions.
- G3 Leak Finder: configurable, rule-based review signals for possible loose-passive preflop play, low 3-bet, high fold-to-3-bet, low/high flop c-bet, high fold-to-flop-c-bet and low postflop aggression frequency. Player and position findings are separate, ordered deterministically, and include observed rate, numerator, denominator, threshold, severity, explanation and review recommendation. Minimum sample gates suppress findings and report insufficient data. It does not estimate money lost or claim statistical significance. Strictly offline.
- G4 Poker Coach: offline coaching reports combining G2 statistics and G3 signals; ranks study recommendations, includes evidence and sample counts, proposes post-session drills and progress checks, validates report consistency, and preserves low-sample caveats. Rule-based, not a trained model; no live-table advice.
- G5 Report Generator: structured and Markdown reports from closed-session E2 metrics, per-stakes breakdowns, chronological recent-session summaries, latest-two-session profit comparison, and optional G4 coaching output. Handles empty/zero-denominator data, mixed blind sizes, deterministic ordering, and documents monetary comparability assumptions. Offline only.
- GitHub Actions regression workflow: active on Python 3.12; updated to Node 24-compatible action releases.

## Test evidence

- GitHub Actions run 46165325451: A1 validation on Ubuntu with Python 3.12.16: **50 passed in 0.08s**.
- GitHub Actions run 46191525403: full regression suite after A2 changes on Ubuntu with Python 3.12.16: **71 passed in 0.10s**.
- GitHub Actions run 46191631466: full regression suite after A3 review and expanded tests on Ubuntu with Python 3.12.16: **93 passed in 0.09s**.
- GitHub Actions run 46191745087: full regression suite after B1 Equity Engine on Ubuntu with Python 3.12.16: **112 passed in 0.54s**.
- GitHub Actions run 46191822000: full regression suite after B2 Monte Carlo on Ubuntu with Python 3.12.16: **141 passed in 0.80s**.
- GitHub Actions run 46191957181: full regression suite after C1 Range Engine on Ubuntu with Python 3.12.16: **179 passed in 1.37s**.
- GitHub Actions run 46192073138: full regression suite after C2 Range-vs-Range Equity on Ubuntu with Python 3.12.16: **201 passed in 2.17s**.
- GitHub Actions run 46192170996: full regression suite after C3 EV Engine on Ubuntu with Python 3.12.16: **225 passed in 2.13s**.
- GitHub Actions run 46192257571: full regression suite after D1 Decision Engine on Ubuntu with Python 3.12.16: **237 passed in 2.05s**.
- GitHub Actions run 46192350142: full regression suite after D2 Decision History & Hand Review on Ubuntu with Python 3.12.16: **259 passed in 2.61s**.
- GitHub Actions run 46192518390: full regression suite after E1 Session Manager on Ubuntu with Python 3.12.16: **290 passed in 2.07s**.
- GitHub Actions run 46192661236: full regression suite after E2 Statistics & Performance and QA fixes on Ubuntu with Python 3.12.16: **321 passed in 2.08s**.
- GitHub Actions run 46192841104: full regression suite after F1 Hold'em Simulator and 40 seeded chip-conservation scenarios on Ubuntu with Python 3.12.16: **379 passed in 2.38s**.
- GitHub Actions run 46192968726: full regression suite after F2 no-limit betting, multi-raise scenarios, short-stack constraints and side-pot tests on Ubuntu with Python 3.12.16: **413 passed in 3.23s**.
- GitHub Actions run 46193024733: final F2 regression after preventing bets into opponents who are already all-in: **413 passed in 2.38s** on Ubuntu with Python 3.12.16.
- GitHub Actions run 46193161540: F3 ante, blind-level, tournament payout and ICM tests: **423 passed in 1.93s** on Ubuntu with Python 3.12.16.
- GitHub Actions run 46193232065: F3 regression including multi-table balancing and a complete 10-player MTT lifecycle: **425 passed in 3.43s** on Ubuntu with Python 3.12.16.
- GitHub Actions run 46193311189: final F3 regression after exporting the public simulation API and testing its imports: **426 passed in 1.86s** on Ubuntu with Python 3.12.16.
- GitHub Actions run 46193797130: G1 parser, action accounting, uncalled returns, multi-pot collections, strict/lenient imports, VPIP/PFR, position mapping and format-boundary tests: **440 passed in 3.40s** on Ubuntu with Python 3.12.16.
- GitHub Actions run 46194243727: full regression after G2 preflop, postflop, position, c-bet, fold-to-c-bet and edge-case tests: **456 passed in 3.55s** on Ubuntu with Python 3.12.16.
- GitHub Actions run 46194591853: full regression after G3 Leak Finder signals, custom thresholds, player/position separation, minimum-sample gates, zero-denominator handling and invalid-input tests: **465 passed in 1.88s** on Ubuntu with Python 3.12.16.
- GitHub Actions run 46248879148: full regression after G4 Poker Coach and README/status integration, including prioritized study plans, all G3 finding mappings, low-sample safeguards, mismatched-report rejection, deterministic output and parameter validation: **481 passed in 2.51s** on Ubuntu with Python 3.12.16.
- GitHub Actions run 46249241548: full regression after G5 report generation, including Markdown output, chronological ordering, stake breakdowns, session comparison, optional coaching section, empty/zero-denominator cases and input validation: **496 passed in 3.57s** on Ubuntu with Python 3.12.16.
- No pytest or Python test-file warnings in the latest G2 run.
- GitHub Actions run 46252103950: full regression after H3 strategic AI integration, SNG/MTT context, seeded Monte Carlo decisions, call-EV thresholds, difficulty levels, short-stack call handling and invalid-configuration tests: **546 passed in 9.00s** on Ubuntu with Python 3.12.16.

- H5 Advanced Poker Intelligence: range preflop per posizione (soglie euristiche), push/fold fino a 12 BB, adattamento a VPIP/PFR/aggressività/fold osservati con gate minimo di 10 decisioni, registro delle decisioni AI con equity/EV/razionale e report Markdown offline. Le letture avversarie sono aggregate a livello tavolo, non range specifici per singolo avversario.

- H6 Poker Solver & Range Intelligence: API offline heads-up per equity mano-vs-range e range-vs-range, texture board, EV check/bet/call/fold e sizing a frazioni del piatto. Fold frequency esplicita, stack cap, rake opzionale e assunzioni/limiti documentati; non è un solver GTO.

- H7 CFR Research & Conditional Ranges: vanilla CFR regret-matching prototype on the exact Kuhn Poker toy game (six chance deals, average strategy) and heuristic postflop action-conditioned range updates that can be chained across streets. The CFR prototype is not a Texas Hold'em solver; action likelihoods are explicit heuristics, not calibrated Bayesian frequencies.

- H8 Bounded Hold'em River CFR+: exact enumeration of compatible weighted private-hand pairs on a fixed five-card board, heads-up compact check/bet/fold/call tree with one bet size, CFR+ regret clipping and linearly weighted average strategies. River-only abstraction; no full Hold'em equilibrium or exploitability claim. A critical root-value aggregation issue was corrected to weight each private-hand matchup by its normalized chance mass.

## Not yet implemented

Rake, all-in-adjusted EV analysis, exact contribution- and side-pot-aware ICM decision valuation, exact combo/frequency opening charts, opponent-specific weighted range modeling, synchronized tournament clocks and hand histories across tables, bounty/PKO, re-entry, late registration, table draw history, final-table deal modeling, offline vision pipeline, model dataset/training, and desktop packaging.

## QA gate

For every module:
1. Review the implementation and boundary conditions.
2. Run focused tests.
3. Run the full regression suite.
4. Fix failures and repeat.
5. Record exact runtime results and platform.

Never treat test files that have merely been authored as passing tests.

- G6 Dashboard: rendering HTML statico e responsive da report G5; KPI, grafici SVG bankroll e profit/loss, tabelle per limite/sessione e coaching G4 opzionale. Output autosufficiente senza JavaScript, CDN o dipendenze aggiuntive; escaping dei contenuti dinamici e confini offline verificati.
- GitHub Actions run 46249881527: full regression dopo G6 Dashboard, inclusi escaping HTML/SVG, report vuoti, valori negativi/zero, campioni singoli, coaching e assenza di asset remoti: **506 passed in 2.37s** su Ubuntu con Python 3.12.16.

- H1 Training Table: controller di sessione offline basato sul simulatore F1/F2, tavoli 2–9 giocatori, stack persistenti, avanzamento singolo/batch, seed riproducibile, reset, snapshot immutabili e renderer HTML responsive di board, piatto, stack e azioni. Le carte private dei giocatori foldati restano nascoste anche allo showdown. Non è ancora una modalità human-vs-AI con input manuale.
- GitHub Actions run 46250480796: full regression dopo H1 e hardening QA, inclusi reset deterministico, conservazione chips, configurazione blinds, escaping HTML e privacy delle carte: **518 passed in 3.67s** su Ubuntu con Python 3.12.16.

- H2 Human vs AI: motore Texas Hold'em No-Limit a turni con posto umano, 1–8 agenti AI, stack persistenti, bui rotanti, legal actions, bet/raise-to, all-in, piatti laterali, showdown e privacy delle carte. Inclusa app web standard-library su localhost con pulsanti Fold/Check/Call/Bet/Raise/All-in e API JSON; nessuna connessione esterna o integrazione con client poker.
- H3 Strategic AI: decisioni AI con equity Monte Carlo riproducibile, call EV, tre livelli di calcolo e contesto SNG/MTT per fase torneo. Non è un solver GTO né un modello neurale addestrato.
- H4 Tournament Training: sessione human-playable SNG 2–9 e MTT 2–81, tavoli AI paralleli simulati round-based, bilanciamento tavoli, ante e blind level progressivi, eliminazioni, classifica e payout. App web su localhost; dopo l'eliminazione umana il resto del torneo può essere simulato automaticamente. ICM usato per le chiamate con prize pool fino a 9 giocatori rimanenti, con distribuzione pro-rata del piatto come approssimazione perché i contributi e l'eleggibilità dei side pot non sono ancora modellati a livello di decisione.
- GitHub Actions run 46251493123: full regression H2, inclusi turni, raise minimi, all-in, chip conservation, privacy carte, API web locale e binding solo loopback: **534 passed in 3.29s** su Ubuntu con Python 3.12.16.

- GitHub Actions run 46252566292: H4 full regression after human-playable SNG/MTT sessions, ante posting, blind-level progression, balanced parallel tables, AI-only round simulation, ICM-aware call valuation, tournament web API, and localhost-only binding: **559 passed in 13.15s** on Ubuntu with Python 3.12.16.

- GitHub Actions run 46253305643: final H5 full regression after positional preflop thresholds, observed opponent tendency aggregation and sample gate, short-stack push/fold, AI decision explanations and offline review reports: **569 passed in 14.14s** on Ubuntu with Python 3.12.16.

- GitHub Actions run 46253653495: H6 full regression after weighted hand-vs-range and range-vs-range equity, board texture classification, check/bet/call/fold EV comparison, pot-fraction sizing, stack caps and rake support: **581 passed in 16.32s** on Ubuntu with Python 3.12.16.

- GitHub Actions run 46253979223: final H7 full regression after correcting player-one counterfactual regret sign and validating Kuhn equilibrium convergence, average-strategy evaluation, action-conditioned weighted ranges and blockers: **590 passed in 22.73s** on Ubuntu with Python 3.12.16.

- GitHub Actions run 46254263970: full regression after initial H8 river CFR+ implementation: **595 passed in 17.09s** on Ubuntu with Python 3.12.16.
- GitHub Actions run 46254543260: H8 review regression after fixing chance-weighted root game value, precomputing hand ranks and enforcing the pair budget during construction: **597 passed in 22.96s** on Ubuntu with Python 3.12.16.
- GitHub Actions run 46254685508: full regression after precomputing cumulative weighted-range distributions and skipping unnecessary river runout sampling: **597 passed in 15.73s** on Ubuntu with Python 3.12.16.
- GitHub Actions run 46254717888: full regression after adding the direct score-only evaluator, integrating it into Monte Carlo, range equity, CFR+, simulation and showdown paths, and comparing it against the reference evaluator over 1,500 randomized hands: **604 passed in 13.63s** on Ubuntu with Python 3.12.16.

- H8.1 adaptive computation: Monte Carlo now supports optional threshold-based stopping with an anytime-valid Hoeffding confidence sequence, minimum samples, fixed batch checks, hard maximum iterations and explicit method/stopping metadata. H3 defaults remain unchanged pending target-hardware benchmark evidence.
- H8.1 benchmark: added `benchmarks/benchmark_engine.py` for flop/turn/river throughput, 1/2/6/8 opponents, H3 decision latency and adaptive sample counts. Timings are local diagnostics, not CI assertions.

- GitHub Actions run 46305017971: H8.1 adaptive Monte Carlo confidence-sequence tests and full regression suite: **613 passed in 12.29s** on Ubuntu with Python 3.12.16. Local timing benchmark added but not yet measured on target hardware.
