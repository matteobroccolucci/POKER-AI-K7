# H3 — Strategic AI for offline training

## Scope

H3 replaces the simple profile-only action policy in the Human vs AI training table with a tournament-aware strategy policy. It is designed for offline practice and post-session learning. It does not connect to, inspect, or provide advice through a live poker client.

## Decision pipeline

For each AI action the policy:

1. Estimates hand equity with the existing seeded Monte Carlo engine against the number of active opponents.
2. Calculates the price of a call and incremental call EV with the existing EV engine.
3. Chooses fold/call/raise or check/bet using equity, call price, stack availability, raise rights, difficulty and opponent profile.
4. Applies conservative tournament-context adjustments for SNG/MTT and early/middle/bubble/final-table stages.

Difficulty controls Monte Carlo effort:
- Beginner: 80 iterations
- Intermediate: 180 iterations
- Advanced: 360 iterations

The random seed is derived from the table's seeded random generator, so a table configured with the same seed is reproducible.

## Configure the training table

The Python API accepts:

- `ai_difficulty`: `beginner`, `intermediate`, or `advanced`
- `tournament_format`: `sng`, `mtt`, or `cash`
- `tournament_stage`: `early`, `middle`, `bubble`, or `final_table`

The localhost training app exposes the SNG/MTT format, stage and difficulty as command-line options:

```bash
python -m training.web_app --difficulty advanced --format mtt --stage bubble
python -m training.web_app --difficulty intermediate --format sng --stage final_table
```

The app remains bound to localhost. The MTT/SNG selection currently tunes the AI policy context on a single training table; it does not yet turn H2 into a complete human-playable multi-table tournament with scheduled blind levels, table balancing, payouts or re-entry.

## Important limitations

- The strategy is Monte Carlo- and EV-informed, but it is not a trained neural model, solver, or GTO implementation.
- Bubble and final-table adjustments are explicit conservative heuristics. They are **not** a full ICM decision calculation. The repository's exact ICM calculator remains a separate simulation/analysis tool.
- The current policy does not yet model position-specific opening ranges, opponent-specific weighted ranges, bounty/PKO value, or tournament payout structures in each action.
- Equity is an estimate whose precision depends on the configured iteration count.
- This module is for offline training only. No live table capture, OCR, overlays, real-time external tournament advice, or betting automation is included.
