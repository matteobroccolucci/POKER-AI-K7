# H5 — Advanced Poker Intelligence

## Scope

H5 upgrades the H3 profile-driven policy with position, stack depth, observed action tendencies and reviewable decision output. It is an offline heuristic strategy layer, not a GTO solver or a trained neural model.

## Position-aware preflop policy

The AI derives its seat position from the dealer button and active table size: UTG/UTG+1/UTG+2, MP, HJ, CO, BTN, SB and BB. Preflop hand classes are scored from pair rank, high-card ranks, suitedness, connectivity and gap. Position-specific opening thresholds are then applied:

- Early positions use tighter thresholds.
- CO and BTN use wider thresholds.
- SB and BB use separate blind-position thresholds.
- Facing a price uses a continuation threshold adjusted by pot odds.

These are transparent score-based heuristic ranges, not imported solver charts or exact combo-frequency charts. The decision output records position and a coarse hand label (premium/value/marginal/fold-range).

## Short-stack push/fold

At 12 big blinds or fewer, preflop decisions switch to a push/fold policy. Shove thresholds vary by position and tournament stage. Facing a raise, the policy combines a position-adjusted hand threshold with estimated equity and the price of the call. Postflop decisions continue to use the H3 equity/EV logic.

## Opponent adaptation

The table retains voluntary action counts by player and street across hands. For each AI decision, it aggregates the observed tendencies of the AI's opponents:

- VPIP and PFR from preflop decisions.
- Aggression from bets/raises/all-ins relative to calls.
- Fold frequency from observed fold/call/raise/all-in decisions.

The adaptation gate requires at least ten observed opponent decisions. It then applies small, explicit adjustments: high fold frequency creates more bluff incentive; high aggression and high VPIP make marginal calls more conservative. These are pooled table-level reads, not a full opponent-specific weighted range model. Forced blinds and antes are not counted as voluntary actions.

## Decision explanations and review

Each AI action stores a StrategyDecision with:
- chosen action and raise-to target;
- Monte Carlo equity, required equity and call EV;
- difficulty and iteration count;
- position, stack in big blinds and coarse preflop range label;
- push/fold flag and opponent adjustment;
- a human-readable rationale.

The localhost browser UI displays recent AI decision explanations. The training.decision_review module aggregates action and position distributions, push/fold frequency and mean equity into a Markdown study report. The review contains decision metadata only; it does not expose hidden opponent hole cards.

## API example

```python
from training.ai_strategy import choose_ai_action

decision = choose_ai_action(
    hole_cards=hero_cards,
    board=board,
    pot=12,
    call_amount=3,
    stack=90,
    street_committed=0,
    current_bet=3,
    min_raise=3,
    can_raise=True,
    opponent_count=1,
    position="CO",
    big_blind=1,
    opponent_tendencies={
        "vpip": 0.32,
        "pfr": 0.21,
        "aggression": 0.58,
        "fold_to_bet": 0.62,
        "sample_count": 24,
    },
    difficulty="advanced",
    seed=42,
)
print(decision.rationale)
```

## Limitations

- Position-specific ranges are heuristic score thresholds, not exact solver charts.
- Opponent tendencies are pooled across active opponents and use a ten-decision minimum sample gate.
- No opponent-specific weighted range vs range calculation is yet connected to each AI decision.
- Push/fold thresholds are heuristics, not Nash equilibrium solutions.
- ICM remains the H4 approximation for calls in small fields; pot ownership/side-pot eligibility is not fully represented.
- The AI is not a trained neural model and does not claim GTO play.

## Safety boundary

H5 remains offline training and simulation. It does not read live poker tables, inspect PokerStars, provide real-time external-game advice, create live overlays, or automate betting.
