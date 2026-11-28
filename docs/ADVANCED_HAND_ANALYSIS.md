# G2 — Advanced offline hand analysis

## Purpose and boundaries

G2 derives player and position statistics from hand histories already imported by G1. It is an offline post-session analysis module. It does not read a live poker client, inspect screen contents, recommend actions during play, or automate betting.

## Usage

```python
from pathlib import Path

from analysis.hand_history import import_pokerstars_text
from analysis.advanced_hand_analysis import analyze_hand_histories

history_text = Path("my_hand_history.txt").read_text(encoding="utf-8")
imported = import_pokerstars_text(history_text)
analysis = analyze_hand_histories(imported.hands)

for player in analysis.players:
    print(
        player.player_id,
        f"VPIP: {player.vpip.value}",
        f"PFR: {player.pfr.value}",
        f"3-bet: {player.three_bet.value}",
        f"Fold to 3-bet: {player.fold_to_three_bet.value}",
        f"Flop c-bet: {player.flop_cbet.value}",
        f"Fold to flop c-bet: {player.fold_to_flop_cbet.value}",
    )

for position in analysis.positions:
    print(position.position, position.hands, position.vpip.value, position.pfr.value)
```

Pass player_id='HeroName' to analyze_hand_histories to return only that player's rows and the position observations belonging to that player. The full hand action sequence is still used to establish the context and opportunity denominators.

## Metrics and definitions

- **VPIP:** hands in which the player voluntarily calls, bets or raises preflop, divided by hands observed. Forced blinds and antes alone do not count.
- **PFR:** hands in which the player raises preflop, divided by hands observed.
- **3-bet:** recorded raises made after an opening raise, divided by recorded actions facing the opening raise.
- **4-bet:** recorded raises made after a 3-bet, divided by recorded responses facing the 3-bet.
- **Fold to 3-bet:** folds among recorded responses facing a 3-bet. The same response window supplies the 4-bet opportunity denominator.
- **Cold call:** a call facing an opening raise by a player who has not previously voluntarily entered the pot in that preflop sequence; blind posters are excluded.
- **Flop continuation bet:** a bet by the last preflop raiser when they act on the flop before an opponent has bet. Checking after checks is a missed opportunity.
- **Turn / river continuation bet:** counted only when the previous-street continuation bet was made and the preflop aggressor has a recorded action before an opponent bets.
- **Fold to c-bet (flop / turn / river):** folds among opponents with a recorded response after the preflop aggressor's continuation bet and before a raise changes the bet being faced.
- **Postflop aggression factor (AF):** (bets + raises) / calls. It is null when there are no calls, rather than infinity.
- **Postflop aggression frequency (AFq):** (bets + raises) / (bets + raises + calls + folds). Checks are excluded from this conventional action denominator.

Rates are returned as Rate objects with numerator, opportunities and value. value is null when the denominator is zero; zero opportunities must not be interpreted as a 0% observed rate.

## Position and street reports

Player rows include street-by-street counts of bets, raises, calls, folds and checks. Position rows aggregate the same hand-level observations for each position label supplied by G1. Monetary net results remain Decimal values.

## Interpretation limits

- Denominators use recorded actions, not inferred actions. A missing or truncated hand may omit an opportunity.
- 3-bet/4-bet and fold-to-3-bet opportunities are counted when the corresponding response action is present in the history. Players who never appear in that response window do not add to the denominator.
- C-bet opportunities require a recorded action by the preflop aggressor. An absent action is not assumed to be a check.
- Aggression factor and frequency are postflop-only and aggregate flop, turn and river actions.
- No all-in-adjusted EV, showdown equity, hand strength at showdown, rake allocation, opponent profiling or decision-quality score is inferred.
- Results describe the imported sample. Small samples and position-specific rates can be unstable; always inspect the numerator and opportunity count alongside the rate.
- PokerStars No-Limit Hold'em text exports only. The project remains strictly offline.