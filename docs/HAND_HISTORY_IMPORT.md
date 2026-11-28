# G1 — PokerStars hand-history import

## Scope and privacy

G1 imports **offline text exports** of PokerStars No-Limit Hold'em hands. It does not connect to PokerStars, inspect a live table, read screen contents, or provide in-game recommendations. Keep exported hand histories on your own machine: they can contain usernames, table identifiers, timestamps and financial results, and must not be committed to this public repository.

The first version supports standard PokerStars cash-hand text structure and common No-Limit Hold'em hand sections. Tournament-specific registration, buy-in, finish-position and bounty metadata are not yet normalized. Other poker sites, Omaha, fixed-limit formats, malformed or nonstandard exports are not supported.

## Basic usage

```python
from pathlib import Path

from analysis.hand_history import import_pokerstars_text, summarize_hand_histories

# Read the user's own offline export; no connection to the poker client.
history_text = Path("my_hand_history.txt").read_text(encoding="utf-8")
result = import_pokerstars_text(history_text)

print(f"Imported hands: {len(result.hands)}")
summary = summarize_hand_histories(result.hands)

for player in summary.players:
    print(
        player.player_id,
        player.hands,
        f"VPIP={player.vpip:.1%}",
        f"PFR={player.pfr:.1%}",
        f"net={player.net}",
    )

for position in summary.positions:
    print(position.position, position.hands, position.net)
```

## Error handling

Strict mode is the default. It stops at the first malformed or unsupported hand and includes the source block number and hand ID in the exception:

```python
from analysis.hand_history import HandHistoryParseError, import_pokerstars_text

try:
    result = import_pokerstars_text(history_text)
except HandHistoryParseError as exc:
    print(f"Import stopped: {exc}")
```

For batch triage, lenient mode keeps valid hands and returns an issue for each rejected block:

```python
result = import_pokerstars_text(history_text, strict=False)
print("Imported:", len(result.hands))
for issue in result.issues:
    print(issue.source_index, issue.message)
```

## Extracted information

- Hand ID, original game header, blind amounts and currency when present.
- Timestamp, table name, maximum seats and button seat.
- Seat numbers, player labels and starting stacks.
- Hero's dealt hole cards when included in the export.
- Flop, turn and river community cards.
- Preflop/postflop blind, ante, fold, check, call, bet and raise actions.
- Uncalled bets returned to players and one or more collected-pot entries.
- Total pot and rake when included in the summary.

ImportedHand.contributions sums chips committed by each player, including blinds/antes and subtracting returned uncalled bets. net_results subtracts contributions from collected amounts. Rake allocation between players is not estimated.

## Summary metrics

- **VPIP:** a player voluntarily calls, bets or raises preflop at least once in a hand. Forced blinds and antes are excluded.
- **PFR:** a player raises preflop at least once in a hand.
- **Net:** collected amounts minus recorded contributions.
- **Position:** assigned relative to the button for tables of 2–9 occupied seats.

Rates are hand-level frequencies, not action-level percentages. Position labels follow the seat order in the imported PokerStars hand. Net results are descriptive and are not an all-in-adjusted EV calculation.

## Known limitations

- No OCR, screenshots, live table access, client integration, bet automation or real-time advice.
- Only PokerStars No-Limit Hold'em text histories are supported.
- Tournament headers may be preserved in the original game field, but tournament IDs, payout results, bounty data and re-entry metadata are not yet parsed into dedicated fields.
- Showdown hand rankings, opponent hole cards, detailed rake allocation, all-in EV and decision-quality metrics are not inferred by this importer.
- The parser uses the exported text as its source of truth; incomplete hand histories may not contain enough information for complete statistics.