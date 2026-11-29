# H6 — Poker Solver & Range Intelligence

## Scope

H6 adds a transparent offline postflop analysis API built on the existing weighted combo ranges, Monte Carlo range equity and EV functions. It is a bounded heads-up decision model, not a complete game-tree solver and not a GTO engine.

## Spot analysis

`engine.solver.analyze_spot` accepts:
- hero hole cards and current board;
- opponent weighted range (standard notation such as `QQ+, AQs, KQo@0.5`);
- current pot and optional bet faced;
- candidate bet sizes as pot fractions;
- an explicit estimate of opponent fold frequency;
- optional stack, rake, hero range, iteration count and seed.

The analysis:
1. Removes combos blocked by hero cards and board from the opponent range.
2. Estimates the actual hero hand's equity against the weighted opponent range with seeded Monte Carlo.
3. Optionally estimates hero-range versus opponent-range equity, a range-level comparison that is separate from the actual hand equity.
4. Classifies board texture (paired, monotone, two-tone, rainbow, connectedness and high card).
5. Compares incremental EV candidates and ranks them.

## EV model

When no bet is faced, the candidates are:
- check, using equity × current pot as a simplified showdown proxy;
- pot-fraction bets, using `calculate_raise_ev` with the supplied fold frequency and same-size call assumption.

When facing a bet, the candidates are:
- fold, with zero incremental EV;
- call, using `calculate_call_ev` and the estimated equity.

Bet sizes are clamped to the supplied effective stack when present. Optional rake percentage and cap are passed through to the existing EV functions.

## Example

```python
from engine.cards import Card
from engine.ranges import parse_range
from engine.solver import analyze_spot

hero = (Card.from_string("As"), Card.from_string("Ah"))
flop = tuple(Card.from_string(card) for card in ("2s", "7d", "9c"))

result = analyze_spot(
    hero,
    parse_range("KK, QQ, JJ, AKs"),
    flop,
    pot=10,
    bet_fractions=(0.33, 0.66, 1.0),
    villain_fold_to_bet=0.25,
    iterations=20_000,
    seed=42,
)
print(result.equity.equity)
print(result.board_texture.texture)
print(result.best_action.label, result.best_action.ev)
```

For range-level analysis, pass `hero_range=parse_range("AA, KK, QQ, AKs")`. The result then includes `range_equity` in addition to the actual hero hand's equity.

## Interpretation and limitations

- The model is heads-up. It does not model multiway range interaction.
- Monte Carlo confidence intervals are reported by the existing range-equity engine; estimates remain subject to sampling error.
- The check EV is a showdown proxy and does not model future streets or future betting.
- Bet EV assumes the opponent either folds at the user-supplied frequency or calls the same amount. It does not model raises, check-raises, multiple response sizes, or equity realization across future streets.
- The same called equity is used for each bet size; the model does not construct a size-dependent continuing range.
- Range-vs-range equity is a distributional comparison, not a full strategy equilibrium or a direct range-advantage EV.
- Position, ICM, tournament payout utility, blockers affecting action frequencies, and multi-street game trees are not solved by H6.
- No output is labeled GTO or solver-optimal. The highest-EV candidate is optimal only within the explicitly supplied simplified model assumptions.

## Safety boundary

H6 is an offline study and simulation module. It does not connect to live poker clients, read live tables, generate real-time external-game advice, create overlays, or automate betting.
