"""Opt-in local benchmark for Monte Carlo equity and AI decision latency.

Run from the repository root:
    python benchmarks/benchmark_engine.py --iterations 3000 --repeats 3

Timings are informational and intentionally are not CI pass/fail thresholds.
"""
from __future__ import annotations

import argparse
import json
from statistics import median
from time import perf_counter

from engine.cards import Card
from engine.monte_carlo import calculate_monte_carlo_equity
from training.ai_strategy import choose_ai_action


def cards(*labels: str) -> tuple[Card, ...]:
    return tuple(Card.from_string(label) for label in labels)


def measure(call, repeats: int) -> tuple[float, object]:
    durations = []
    result = None
    for _ in range(repeats):
        started = perf_counter()
        result = call()
        durations.append(perf_counter() - started)
    return median(durations), result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=3000, help="Monte Carlo maximum trials")
    parser.add_argument("--repeats", type=int, default=3, help="measurements per scenario")
    parser.add_argument("--seed", type=int, default=20261129)
    args = parser.parse_args()
    if args.iterations <= 0 or args.repeats <= 0:
        parser.error("--iterations and --repeats must be positive")

    hero = cards("As", "Ad")
    streets = {
        "flop": cards("2s", "7d", "9c"),
        "turn": cards("2s", "7d", "9c", "Jh"),
        "river": cards("2s", "7d", "9c", "Jh", "4c"),
    }
    output = {
        "environment_note": "Record Python version, CPU and OS alongside this output for comparisons.",
        "equity": [],
        "ai_decision": [],
        "adaptive_equity": [],
    }

    for street, board in streets.items():
        for opponents in (1, 2, 6, 8):
            elapsed, result = measure(
                lambda: calculate_monte_carlo_equity(
                    hero, board, opponent_count=opponents,
                    iterations=args.iterations, seed=args.seed,
                ),
                args.repeats,
            )
            output["equity"].append({
                "street": street,
                "opponents": opponents,
                "iterations": result.iterations,
                "median_ms": round(elapsed * 1000, 3),
                "trials_per_second": round(result.iterations / elapsed, 1),
                "equity": round(result.equity, 6),
                "confidence_interval": result.confidence_interval,
            })

    for opponents in (1, 2, 6, 8):
        elapsed, decision = measure(
            lambda: choose_ai_action(
                hero, streets["flop"], pot=10, call_amount=2, stack=100,
                street_committed=0, current_bet=2, min_raise=2,
                can_raise=True, opponent_count=opponents,
                difficulty="advanced", profile="balanced",
                tournament_format="cash", tournament_stage="middle",
                seed=args.seed,
            ),
            args.repeats,
        )
        output["ai_decision"].append({
            "opponents": opponents,
            "configured_iterations": decision.iterations,
            "median_ms": round(elapsed * 1000, 3),
            "action": decision.action,
            "equity": round(decision.equity, 6),
        })

    for opponents in (1, 2, 6, 8):
        elapsed, result = measure(
            lambda: calculate_monte_carlo_equity(
                hero, streets["flop"], opponent_count=opponents,
                iterations=args.iterations, min_iterations=min(500, args.iterations),
                batch_size=250, decision_threshold=0.45, seed=args.seed,
            ),
            args.repeats,
        )
        output["adaptive_equity"].append({
            "opponents": opponents,
            "max_iterations": args.iterations,
            "actual_iterations": result.iterations,
            "stopping_reason": result.stopping_reason,
            "confidence_method": result.confidence_method,
            "median_ms": round(elapsed * 1000, 3),
            "equity": round(result.equity, 6),
            "confidence_interval": result.confidence_interval,
        })

    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
