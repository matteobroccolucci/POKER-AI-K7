# POKER AI K7

Local-first Texas Hold'em training, simulation, and offline hand-analysis project.

> **Current status:** repository scaffold only. Engine modules discussed during planning have not yet been restored as source files or validated in this repository.

## Scope

- Texas Hold'em cash-game simulation (initial target: NL10).
- Poker mathematics: pot odds, hand evaluation, equity, ranges, and expected value.
- Offline hand-history review and session statistics.
- Synthetic training-table rendering and offline card/OCR recognition.
- Training coach for simulated hands and post-session analysis.

## Safety and platform boundaries

This project is for training, simulation, and offline analysis. It must not capture or inspect a live PokerStars table, provide real-time assistance during play, overlay advice on a live poker client, automate bets, or interact with a poker client.

## Development environment

- Windows 10/11
- Python 3.12
- Git

Create and activate a virtual environment:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -e .[dev]
```

Run tests:

```powershell
python -m pytest -q
```

## Repository layout

```text
analysis/       behavioral analysis and hand review
config/         application configuration
data/           local datasets (not committed)
engine/         poker rules, cards, equity, ranges, EV
reports/        generated reports (not committed)
simulation/     Monte Carlo and simulation utilities
tests/          unit and regression tests
training/       standalone training-table simulator and coach
vision/         offline image processing and card recognition
```

## Quality policy

Every module must receive code review, edge-case checks, unit tests, regression tests, and a local runtime test before it is marked complete. Test definitions are not evidence that tests passed. Record the exact command and result for each verified test run.

## Contributions

Contributions should use focused branches and pull requests. Include tests for behavioral changes. Do not commit credentials, private hand histories, personal data, generated datasets, or trained model binaries.

## License

No license has been selected yet. Until one is added, standard copyright restrictions apply.
