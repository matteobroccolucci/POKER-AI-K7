# H7 — CFR Research Prototype and Conditional Ranges

## Scope

H7 introduces two research components for offline study:

1. A vanilla Counterfactual Regret Minimization (CFR) implementation on the fully enumerable two-player Kuhn Poker game.
2. A heuristic action-conditioned weighted-range updater for postflop Hold'em hand review.

These are deliberately separate. The CFR implementation is not a Texas Hold'em solver, and the conditional range updater does not claim Nash equilibrium or calibrated Bayesian likelihoods.

## Kuhn Poker CFR

Module: `engine.cfr_kuhn`

```python
from engine.cfr_kuhn import train_kuhn_cfr

result = train_kuhn_cfr(iterations=100_000)
print(result.player_zero_value)
print(result.as_dict())
```

- Uses the three-card J/Q/K Kuhn Poker game and enumerates all six ordered private-card deals.
- Uses regret matching and accumulates the average behavioral strategy.
- Returns the average game value for player zero and action probabilities by information set.
- Iterations are bounded to protect runtime.
- The known equilibrium value for player zero is -1/18 ante units; convergence is tested with a tolerance.

This is an algorithm validation environment only. It cannot be used to infer Hold'em actions, ranges, or bet sizes.

## Action-conditioned opponent ranges

Module: `engine.conditional_ranges`

```python
from engine.cards import Card
from engine.ranges import parse_range
from engine.conditional_ranges import condition_range_on_action

board = tuple(Card.from_string(card) for card in ("As", "7d", "2c"))
prior = parse_range("AA, KK, QQ, 99, AQs, KQs")
posterior = condition_range_on_action(prior, board, "bet", aggression=0.6)
```

For each combo, the module:
- removes board-blocked combinations;
- estimates a coarse hand-strength score from the hand evaluator;
- applies an explicit action-likelihood heuristic for check, bet, call, raise or fold;
- multiplies the prior combo weight by that likelihood.

The returned range can be passed to another conditioning step on a later street, allowing a sequence of observed flop/turn/river actions to update the prior incrementally. Weights preserve relative posterior mass and are not renormalized.

## Limitations

- The action likelihood functions are transparent heuristics, not measured population frequencies, user-specific training, or calibrated Bayesian models.
- The strength score is based on current made-hand category and tiebreak values; it does not explicitly model draws, blockers' strategic effects, range interaction or future equity.
- Repeated conditioning is possible but does not model a full betting tree, sizing-dependent action frequencies, position, stack depth or multiway pots.
- Kuhn CFR is exact for its tiny abstract game only. No Texas Hold'em CFR, postflop game-tree solving, exploitability report or GTO strategy is delivered by H7.
- No AI output should be interpreted as a guaranteed winning strategy.

## Safety boundary

Both components are for offline training and simulation. They do not connect to live poker clients, inspect live tables, provide real-time external-game advice, create overlays, or automate betting.
