# Development status

## Verified in this repository

- Repository scaffold and Python packaging metadata: committed.
- A1 Pot Odds Engine: source and unit tests added; local Windows runtime tests pending.
- A2 Card Engine: source and unit tests added; local Windows runtime tests pending.
- A3 Hand Evaluator: source and unit tests added; local Windows runtime tests pending.

## Not yet restored

Equity, Monte Carlo, ranges, EV sizing, behavioral analysis, hand review, the full training simulator, offline vision pipeline, model dataset/training, session manager, statistics and desktop packaging.

## QA gate

For every module:
1. Review the implementation and boundary conditions.
2. Run focused tests.
3. Run the full regression suite.
4. Fix failures and repeat.
5. Record exact runtime results and platform.

Never treat test files that have merely been authored as passing tests.
