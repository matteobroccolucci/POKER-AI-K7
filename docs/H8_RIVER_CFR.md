# H8 — Bounded Texas Hold'em River CFR+

## Scope

H8 introduces the first CFR+ engine that evaluates actual Texas Hold'em hand rankings and weighted Hold'em ranges. To keep the game tree enumerable and the result auditable, the initial abstraction is heads-up and river-only: a fixed five-card board, two weighted private-hand ranges, one bet size and a compact action tree.

This is not a full no-limit Hold'em solver, does not solve flop/turn transitions, and must not be described as GTO for unrestricted Hold'em.

## API

Module: `engine.cfr_holdem_river`

```python
from engine.cards import Card
from engine.ranges import parse_range
from engine.cfr_holdem_river import solve_river_cfr

board = tuple(Card.from_string(card) for card in ("2s", "5d", "8c", "Jh", "Ks"))
result = solve_river_cfr(
    board,
    parse_range("AA, KK, QQ, AKs"),
    parse_range("JJ, TT, AQs, KQs"),
    pot=10,
    bet_size=5,
    iterations=500,
)
for node in result.strategies:
    print(node.player, node.private_hand, node.history, node.actions, node.probabilities)
```

## Abstract action tree

- Player 0: check or bet.
- After check, player 1: check or bet.
- After a bet, the opponent: fold or call.
- After check-bet, player 0: fold or call.
- Showdown utilities use the existing Hold'em hand evaluator on the fixed board.

Both ranges are filtered against board blockers. Every compatible private-hand pair is enumerated as a chance outcome, weighted by the product of its two combo weights and normalized over compatible pairs.

## CFR+ details

- Information sets are keyed by acting player, that player's private combo and public action history.
- Regret matching selects the current strategy.
- Counterfactual regret updates are accumulated over the complete weighted chance set.
- Cumulative regrets are clipped at zero after each full iteration (CFR+).
- Average strategies use linear iteration weighting.
- A computation budget bounds compatible-combo-pairs × iterations. Large ranges must be narrowed or solved at a lower iteration count.

## Important interpretation limits

- River-only: no flop/turn chance nodes or future-street betting.
- One fixed bet size: no multiple sizes, raises, re-raises, all-in branches or bet-size abstraction.
- Heads-up only; no multiway interaction, side pots, rake, position or tournament ICM.
- Exact chance enumeration applies only to the supplied ranges and fixed board.
- The result is a strategy for this restricted game abstraction, not a universal action recommendation.
- Exploitability / NashConv is not yet reported; no convergence-to-equilibrium claim is made for arbitrary Hold'em spots.
- The returned game value is centered zero-sum chip utility under the documented pot/bet abstraction.

## Safety boundary

H8 is an offline research and training engine. It does not read live tables, connect to poker clients, provide real-time external-game advice, create overlays, or automate betting.
