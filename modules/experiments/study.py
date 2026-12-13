"""Command-line matched laboratory experiments."""

import argparse
from dataclasses import replace
from uuid import uuid4

from modules.config import (
    DEFAULT_GA,
    DEFAULT_MACHINES,
    DURATION_CHANGE,
    LAB_MINUTES,
    RESULTS,
)
from modules.experiments.comparison import compare_records
from modules.experiments.sessions import snapshot
from modules.experiments.workloads import PROFILES, workload
from modules.scheduling.live_day import LiveDay
from modules.scheduling.models import Lab
from modules.scheduling.preparation import preparation_rules
from modules.scheduling.projection import POLICIES

SCENARIOS = ("uniform", "high", "mixed", "stress", "uncertain", "low")


def records(
    patterns,
    days,
    seed,
    count,
    config,
    policies,
    *,
    horizon=LAB_MINUTES,
    machines=None,
    opening=0,
    short_ratio=0.5,
    probability=None,
    magnitude=None,
    preparation="sequence",
    profile="balanced",
    early_probability=None,
    reduction=DURATION_CHANGE,
    duration_range=(30, 105),
):
    machines = machines or DEFAULT_MACHINES
    preset_early, preset_late = PROFILES[profile]
    custom = (
        early_probability not in (None, preset_early)
        or probability not in (None, preset_late)
        or magnitude is not None
        or tuple(reduction) != DURATION_CHANGE
    )
    profile_label = f"{profile} (custom)" if custom else profile
    lab = Lab.from_counts(machines, horizon)
    for pattern in patterns:
        n = (
            count * 2
            if pattern == "high"
            else max(0, count // 4)
            if pattern == "low"
            else count
        )
        for day_index in range(days):
            day_seed = seed + 100000 * SCENARIOS.index(pattern) + day_index
            trace = workload(
                n,
                opening,
                opening + horizon,
                machines,
                day_seed,
                pattern=pattern,
                short_ratio=short_ratio,
                probability=probability,
                magnitude=magnitude,
                profile=profile,
                early_probability=early_probability,
                reduction=reduction,
                duration_range=duration_range,
            )
            day = LiveDay(
                lab,
                opening,
                day_seed,
                "FCFS",
                config,
                trace,
                preparation=preparation_rules(preparation),
            )
            day.advance(opening + horizon)
            record = snapshot(day, uuid4().hex, n)
            record.update(
                condition=f"{pattern} {preparation} {profile_label}",
                profile=profile,
                policies=list(policies),
                generator={
                    "pattern": pattern,
                    "count": n,
                    "short_ratio": short_ratio,
                    "early_probability": early_probability,
                    "reduction": reduction,
                    "probability": probability,
                    "magnitude": magnitude,
                    "duration_range": duration_range,
                },
            )
            yield record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("quick", "full"))
    parser.add_argument("--days", type=int)
    parser.add_argument("--count", type=int, default=40)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--scenarios", nargs="+", choices=SCENARIOS)
    parser.add_argument("--policies", nargs="+", choices=POLICIES, default=POLICIES)
    parser.add_argument("--threshold", type=float)
    parser.add_argument(
        "--weights",
        type=float,
        nargs=3,
        metavar=("WAIT", "EXCESS", "INCOMPLETE"),
        default=(
            DEFAULT_GA.wait_weight,
            DEFAULT_GA.starvation_weight,
            DEFAULT_GA.incomplete_weight,
        ),
    )
    parser.add_argument(
        "--bands",
        type=int,
        nargs=2,
        metavar=("SHORT_BELOW", "LONG_ABOVE"),
        default=(DEFAULT_GA.short_boundary, DEFAULT_GA.long_boundary),
    )
    parser.add_argument("--aging", type=float, default=DEFAULT_GA.aging_constant)
    parser.add_argument("--horizon", type=int, default=LAB_MINUTES)
    parser.add_argument("--short-ratio", type=float, default=0.5)
    parser.add_argument("--duration-range", type=int, nargs=2, default=(30, 105))
    parser.add_argument(
        "--preparation",
        choices=("none", "fixed", "sequence", "reset"),
        default="sequence",
    )
    parser.add_argument("--budget", type=int, default=DEFAULT_GA.evaluation_budget)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--profile", choices=PROFILES, default="balanced")
    parser.add_argument("--early-probability", type=float)
    parser.add_argument("--reduction", type=float, nargs=2, default=DURATION_CHANGE)
    parser.add_argument("--probability", type=float)
    parser.add_argument("--magnitude", type=float, nargs=2)
    parser.add_argument("--population", type=int, default=DEFAULT_GA.population_size)
    parser.add_argument("--samples", type=int, default=DEFAULT_GA.monte_carlo_runs)
    args = parser.parse_args()
    patterns = args.scenarios or SCENARIOS
    days = args.days if args.days is not None else 30 if args.mode == "full" else 2
    if days < 1 or days >= 100000:
        parser.error("Choose 1 to 99999 independent days")
    seed = (
        args.seed if args.seed is not None else 2000000 if args.mode == "full" else 171
    )
    wait_weight, starvation_weight, incomplete_weight = args.weights
    config = replace(
        DEFAULT_GA,
        evaluation_budget=args.budget,
        wait_weight=wait_weight,
        starvation_weight=starvation_weight,
        incomplete_weight=incomplete_weight,
        short_boundary=args.bands[0],
        long_boundary=args.bands[1],
        threshold=args.threshold,
        aging_constant=args.aging,
        population_size=args.population,
        monte_carlo_runs=args.samples,
    )

    sessions = records(
        patterns,
        days,
        seed,
        args.count,
        config,
        args.policies,
        horizon=args.horizon,
        short_ratio=args.short_ratio,
        probability=args.probability,
        preparation=args.preparation,
        profile=args.profile,
        early_probability=args.early_probability,
        reduction=args.reduction,
        magnitude=args.magnitude,
        duration_range=args.duration_range,
    )

    print(
        compare_records(sessions, RESULTS / "research" / "runs", workers=args.workers),
        flush=True,
    )


if __name__ == "__main__":
    main()
