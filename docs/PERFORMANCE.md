# Performance review and optimizations

## Review scope

This review focused on the hot paths used by offline Monte Carlo equity, weighted range equity, showdown evaluation and the bounded river CFR+ engine. The changes preserve the existing public result types and keep the reference evaluator available when the selected five cards are needed.

## Implemented optimizations

### 1. Score-only Hold'em evaluator

Module: `engine.hand_evaluator.evaluate_hand_score`

The reference `evaluate_hand` evaluates all five-card subsets of a 5–7-card hand and retains the best five cards. That is useful when callers need `best_five`, but Monte Carlo and showdown callers generally need only a comparable score.

The new score-only path calculates category and kickers directly from rank/suit counts. It avoids enumerating up to 21 five-card subsets and avoids constructing a `HandRank`/best-five result in hot loops.

Integrated into:
- Monte Carlo equity;
- weighted range equity;
- river CFR+ rank precomputation;
- simulator hand-strength and showdown comparisons;
- human-vs-AI hand-strength and showdown comparisons.

The original `evaluate_hand` remains unchanged for callers that need the actual best-five cards.

Correctness is checked against the reference evaluator for 1,500 deterministic random hands (500 each of 5, 6 and 7 cards), plus special straight-flush, wheel, full-house, two-pair and flush patterns.

### 2. Weighted range sampling

Module: `engine.range_equity`

Previously each trial rebuilt opponent weight lists and passed them to `random.choices`, which rebuilds cumulative weights for every draw. The optimized path:
- removes first-range combos that have no compatible opponent combo;
- precomputes each compatible opponent row's cumulative weights;
- precomputes the first-range cumulative joint masses;
- samples with binary search (`bisect_right`) in O(log n) per weighted draw;
- skips deck filtering and sampling entirely when the board is already a river.

The joint probability remains proportional to the product of the two combo weights. This is a sampling implementation change, not a change to the equity model.

### 3. River CFR+ construction and expected value

Module: `engine.cfr_holdem_river`

The review found and fixed an expected-value aggregation defect: the reported root game value had summed combo-pair utilities without multiplying each by its normalized chance probability. Regret updates already used chance weights; the reported value now uses the same normalized chance distribution.

Additional improvements:
- hand scores are evaluated once per combo, not once per opponent pair;
- card overlap checks avoid allocating a set for every pair;
- the combo-pair computation budget is enforced during pair construction, so broad ranges fail early instead of allocating/evaluating the full Cartesian product first.

Regression tests verify a known winning range's expected value is not multiplied by the number of combo pairs and that over-budget ranges are rejected early.

## Observed CI timings

GitHub Actions full-suite observations on Ubuntu / Python 3.12:

| Run | Tests | Elapsed |
|---|---:|---:|
| Before performance review, H8 baseline | 597 | 22.96 s |
| After cumulative weighted sampling | 597 | 15.73 s |
| After score-only evaluator integration | 604 | 13.63 s |

The final run contains seven additional equivalence/regression tests and completed in about 41% less elapsed time than the 597-test pre-optimization run. These are CI wall-clock observations, not a controlled microbenchmark; shared-runner variability means they should not be interpreted as a guaranteed per-action speedup.

## H8.1 adaptive Monte Carlo and local benchmark

`calculate_monte_carlo_equity` now has an opt-in `decision_threshold` mode. In this mode, `iterations` is a hard maximum, sampling proceeds in batches, and no early stop is permitted before `min_iterations`. At each look it uses an anytime-valid Hoeffding confidence sequence with an alpha-spending schedule across looks; it stops only if the entire interval is above or below the supplied threshold. If the interval overlaps the threshold, the full budget is used. The result exposes `confidence_method` and `stopping_reason`, and its `confidence_interval` is the conservative sequential interval. The default call path remains fixed-iteration with its existing normal-approximation interval.

This mode is an opt-in analysis primitive; H3's default 80/180/360 iteration policy is intentionally unchanged until real decision-level benchmarks demonstrate that adaptive stopping improves latency without degrading decision quality.

Run `python benchmarks/benchmark_engine.py --iterations 3000 --repeats 3` from the repository root to measure flop/turn/river equity throughput at 1, 2, 6 and 8 opponents, H3 decision latency at the same table sizes, and adaptive-vs-fixed trial counts. The script reports median wall time and uncertainty metadata; it is not part of CI and imposes no hardware-dependent pass/fail thresholds.

## Remaining opportunities

1. Extend the benchmark to weighted range widths and CFR+ tree sizes, then record results on the target Windows hardware.
2. Consider optional compiled acceleration only after profiling demonstrates that hand evaluation remains dominant. The pure-Python implementation should remain the portable reference.
3. Consider caching repeated analysis only with a complete cache key including cards, board, ranges, iterations, seed and all model assumptions.

## Quality boundary

Speed changes must preserve seeded reproducibility where promised, weighted combo probabilities, blocker handling, chip/EV conventions and the reference evaluator's ranking. No speed optimization should turn a low-confidence estimate into an apparently exact recommendation.


Adaptive sampling correctness is covered by tests for minimum sample enforcement, threshold separation, full-budget fallback, reproducibility and invalid configuration. Sequential intervals are intentionally wider than fixed-sample normal intervals; early stopping may therefore be uncommon, especially with multiway pot-share variance.


## H8.1 CI verification

GitHub Actions run 46305017971 on Ubuntu / Python 3.12.16: **613 passed in 12.29s**, including adaptive stopping validation and the existing full regression suite. The benchmark script itself is opt-in and was not run on the hosted CI runner; collect its output on the target Windows machine before claiming real-world latency improvements.
