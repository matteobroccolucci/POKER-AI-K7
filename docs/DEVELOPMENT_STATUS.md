# Development status

## Verified in this repository

- Repository scaffold and Python packaging metadata: committed.
- A1 Pot Odds Engine: reviewed and hardened against numeric conversion and arithmetic overflow; focused edge-case tests added.
- A2 Card Engine: source and unit tests added; implementation review pending.
- A3 Hand Evaluator: source and unit tests added; implementation review pending.
- GitHub Actions regression workflow: added for Python 3.12.

## Test evidence

- GitHub Actions run 46165325451 on Ubuntu with Python 3.12.16: **50 passed in 0.08s**, no pytest or Python test-file warnings.
- Earlier local Windows run before the A1 hardening: 39 passed. The updated GitHub revision has not yet been re-tested locally on Windows.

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
