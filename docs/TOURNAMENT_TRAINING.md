# H4 — Human-playable SNG and MTT tournaments

## Scope

H4 extends the H2 human-vs-AI table into an offline tournament session:

- Sit & Go: 2–9 entrants.
- Multi-table tournament: 2–81 entrants.
- A human-controlled table with profile-driven AI opponents.
- One AI-only hand per other active table for each tournament round.
- Balanced table regrouping after every round, including movement into a final table.
- Blind and ante levels advance after the configured number of tournament rounds.
- Eliminations, provisional standings, finishing places and prize-pool payouts.
- A localhost-only browser UI.

The human plays one hand at their table. Once that hand is complete, the other tables complete one simulated hand each. The tournament then updates stacks, removes eliminated players, rebalances tables and starts the next human hand. This is a round-based training model, not a synchronized real-time tournament clock.

## Start the tournament UI

Sit & Go with six entrants:

```bash
python -m training.tournament_web_app --format sng --players 6 --stack 100 --prize-pool 100
```

18-player MTT:

```bash
python -m training.tournament_web_app --format mtt --players 18 --stack 100 --prize-pool 180 --payouts 0.5,0.3,0.2 --difficulty advanced
```

Open `http://127.0.0.1:8766`. The server accepts loopback addresses only and uses the Python standard library. No CDN, external network call, or poker-client integration is used.

When the human is eliminated, the UI offers to complete the remaining tournament through AI-only simulated rounds and display the final finishing order and payouts.

## Tournament rules and current boundaries

- Tables are rebalanced into groups of 2–9 players after each round. The human remains on the manually controlled table while the active field is regrouped.
- Blind levels and antes are applied consistently to the human table and AI-only tables.
- The tournament session uses the existing seeded no-limit hand simulator for the AI-only tables.
- Prize percentages must be non-negative and sum exactly to 1.
- The SNG mode rejects fields above nine; use MTT for larger fields.
- The default browser app binds to `127.0.0.1`; non-loopback binds are rejected.

## ICM-aware AI

When the tournament has a paid prize pool and no more than nine players remain, AI call decisions can use the existing exact ICM payout calculator to compare the expected payout of calling with the modeled fold outcome. Monte Carlo win/tie/loss frequencies from H3 supply the outcome probabilities.

**Pot ownership is approximated**: the decision context does not contain every opponent's exact contribution and side-pot eligibility, so the existing pot is allocated pro-rata among opponents for fold/loss/tie scenarios. The ICM payout calculation for each modeled stack distribution is exact, but the action EV is not a fully contribution-aware ICM solver. Fields above nine active players use the H3 equity/EV and tournament-stage policy without exact ICM action valuation.

The AI is Monte Carlo- and EV-informed, not a trained neural model, GTO solver, or commercial poker solver.

## QA and safety

H4 tests cover SNG ante/blind progression, MTT table balancing and round progression, chip conservation, eliminated-player completion, ICM valuation boundaries, API payloads, and localhost-only binding.

This remains an offline training and simulation tool. It must not capture or inspect live poker tables, provide real-time external-game advice, create overlays, or automate betting. User-supplied hand histories remain private and must not be committed.
