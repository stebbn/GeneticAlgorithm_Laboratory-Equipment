"""Command-line matched laboratory experiments."""

import argparse
from dataclasses import replace
from uuid import uuid4

from modules.config import CAPACITIES, QUICK_GA, RESULTS
from modules.experiments.research import compare_records, snapshot
from modules.experiments.workloads import PROFILES, workload
from modules.scheduling.live_day import LiveDay
from modules.scheduling.models import Lab
from modules.scheduling.scheduler import QUEUE_POLICIES

SCENARIOS = ("uniform", "high", "mixed", "stress", "uncertain", "low")
WEIGHTS = {
    "efficiency": (0.70, 0.10, 0.20),
    "balanced": (0.45, 0.35, 0.20),
    "fairness": (0.25, 0.55, 0.20),
    "strong": (0.15, 0.65, 0.20),
}


def records(
    patterns,
    days,
    seed,
    count,
    config,
    policies,
    *,
    horizon=480,
    machines=None,
    opening=0,
    label="",
    short_ratio=0.5,
    probability=None,
    magnitude=None,
    profile="balanced",
    early_probability=None,
    reduction=(0.1, 0.4),
    duration_range=(30, 105),
):
    machines = machines or CAPACITIES["limited"]
    preset_early, preset_late = PROFILES[profile]
    custom = (
        early_probability not in (None, preset_early)
        or probability not in (None, preset_late)
        or magnitude is not None
        or tuple(reduction) != (0.1, 0.4)
    )
    profile_label = f"{profile} (custom)" if custom else profile
    config = replace(config, shared_projection=profile != "legacy")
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
                queue=True,
                pattern=pattern,
                short_ratio=short_ratio,
                probability=probability,
                magnitude=magnitude,
                profile=profile,
                early_probability=early_probability,
                reduction=reduction,
                duration_range=duration_range,
            )
            day = LiveDay(lab, opening, day_seed, "FCFS", config, trace, queue=True)
            day.advance(opening + horizon)
            record = snapshot(day, uuid4().hex, n)
            record.update(
                condition=" ".join(filter(None, (pattern, profile_label, label))),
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
    parser.add_argument("mode", choices=("quick", "full", "sensitivity"))
    parser.add_argument("--days", type=int)
    parser.add_argument("--count", type=int, default=40)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--scenarios", nargs="+", choices=SCENARIOS)
    parser.add_argument(
        "--policies", nargs="+", choices=QUEUE_POLICIES, default=QUEUE_POLICIES
    )
    parser.add_argument("--threshold", type=float, default=120)
    parser.add_argument(
        "--weights",
        type=float,
        nargs=3,
        metavar=("WAIT", "EXCESS", "INCOMPLETE"),
        default=WEIGHTS["balanced"],
    )
    parser.add_argument(
        "--bands",
        type=int,
        nargs=2,
        metavar=("SHORT_BELOW", "LONG_ABOVE"),
        default=(45, 90),
    )
    parser.add_argument("--aging", type=float, default=60)
    parser.add_argument("--horizon", type=int, default=480)
    parser.add_argument("--capacity", choices=CAPACITIES, default="limited")
    parser.add_argument("--short-ratio", type=float, default=0.5)
    parser.add_argument("--duration-range", type=int, nargs=2, default=(30, 105))
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--profile", choices=PROFILES, default="balanced")
    parser.add_argument("--early-probability", type=float)
    parser.add_argument("--reduction", type=float, nargs=2, default=(0.1, 0.4))
    parser.add_argument("--probability", type=float)
    parser.add_argument("--magnitude", type=float, nargs=2)
    parser.add_argument("--population", type=int, default=10)
    parser.add_argument("--generations", type=int, default=8)
    parser.add_argument("--samples", type=int, default=12)
    args = parser.parse_args()
    development = args.mode == "sensitivity"
    patterns = args.scenarios or (("mixed",) if development else SCENARIOS)
    days = args.days if args.days is not None else 30 if args.mode == "full" else 2
    if days < 1 or days >= 100000:
        parser.error("Choose 1 to 99999 independent days")
    seed = (
        args.seed if args.seed is not None else 1000000 if args.mode == "full" else 171
    )
    wait_weight, starvation_weight, incomplete_weight = args.weights
    config = replace(
        QUICK_GA,
        wait_weight=wait_weight,
        starvation_weight=starvation_weight,
        incomplete_weight=incomplete_weight,
        short_boundary=args.bands[0],
        long_boundary=args.bands[1],
        threshold=args.threshold,
        aging_constant=args.aging,
        population_size=args.population,
        generations=args.generations,
        monte_carlo_runs=args.samples,
    )

    def sessions():
        settings = [("", config)]
        if development:
            settings = [
                (
                    name,
                    replace(
                        config, wait_weight=w, starvation_weight=s, incomplete_weight=i
                    ),
                )
                for name, (w, s, i) in WEIGHTS.items()
            ]
            settings.extend(
                (f"threshold-{t}", replace(config, threshold=t)) for t in (60, 90, 180)
            )
            settings.extend(
                (f"aging-{a}", replace(config, aging_constant=a)) for a in (30, 120)
            )
        for name, setting in settings:
            yield from records(
                patterns,
                days,
                seed,
                args.count,
                setting,
                args.policies,
                horizon=args.horizon,
                machines=CAPACITIES[args.capacity],
                label=name,
                short_ratio=args.short_ratio,
                probability=args.probability,
                profile=args.profile,
                early_probability=args.early_probability,
                reduction=args.reduction,
                magnitude=args.magnitude,
                duration_range=args.duration_range,
            )

    print(
        compare_records(
            sessions(), RESULTS / "research" / "runs", workers=args.workers
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
