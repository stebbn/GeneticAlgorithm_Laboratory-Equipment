import platform
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from uuid import uuid4

import numpy as np

from modules.scheduling.projection import POLICIES

from .exports import save_json, write_csv
from .sessions import (
    REQUEST_FIELDS,
    SERVICE_FIELDS,
    replay,
    tables,
)


def write_intervals(path, conditions):
    intervals = []
    rng = np.random.default_rng(171)
    for condition, baseline, metric in sorted({(c, b, m) for c, b, m, _ in conditions}):
        sample = np.array(
            [
                x
                for c, b, m, x in conditions
                if (c, b, m) == (condition, baseline, metric)
            ]
        )
        lower, upper = (None, None)
        if len(sample) > 1:
            draws = rng.choice(sample, size=(2000, len(sample)), replace=True)
            lower, upper = np.quantile(draws.mean(axis=1), [0.025, 0.975])
        intervals.append(
            {
                "condition": condition,
                "baseline": baseline,
                "metric": metric,
                "days": len(sample),
                "median": np.median(sample),
                "sd": sample.std(ddof=1) if len(sample) > 1 else None,
                "mean_difference": sample.mean(),
                "lower": lower,
                "upper": upper,
            }
        )
    write_csv(
        path / "wait_intervals.csv",
        (
            "condition",
            "baseline",
            "metric",
            "days",
            "median",
            "sd",
            "mean_difference",
            "lower",
            "upper",
        ),
        intervals,
    )


def replay_day(record, selected):
    """Run one independent day in a worker. Only the parent writes results."""
    policies = policies_for(record, selected)
    return [replay(record, policy) for policy in policies]


def policies_for(record, selected):
    return selected or record.get("policies") or POLICIES


def matched_days(records, selected, workers):
    if workers <= 1:
        for record in records:
            yield record, None
        return

    # Limit queued work and collect in seed order for reproducible exports.
    pending = deque()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for record in records:
            pending.append((record, pool.submit(replay_day, record, selected)))
            if len(pending) >= workers * 2:
                yield pending.popleft()
        yield from pending


def duration_groups(rows, sid, policy, condition):
    bands = {}
    for name in ("short", "medium", "long"):
        subset = [r for r in rows if r["duration_group"] == name]
        waits = [r["wait_minutes"] for r in subset]
        count = len(subset)
        completed = sum(r["status"] == "completed" for r in subset)
        never = sum(r["status"] == "never_started" for r in subset)
        band = {
            "session_id": sid,
            "policy": policy,
            "condition": condition,
            "band": name,
            "arrivals": count,
            "completed": completed,
            "never_started": never,
            "mean_wait_minutes": np.mean(waits) if count else None,
            "median_wait_minutes": np.median(waits) if count else None,
            "excessive_wait_rate": np.mean([r["excessive"] for r in subset])
            if count
            else None,
            "completion_rate": completed / count if count else None,
            "never_started_rate": never / count if count else None,
        }
        bands[name] = band
    return bands


def compare_records(records, root, selected=None, *, progress=None, workers=1):
    path = Path(root) / uuid4().hex
    path.mkdir(parents=True)
    requests, outcomes, metrics, differences = [], [], [], []
    decisions, groups, conditions = [], [], []
    for index, (record, future) in enumerate(matched_days(records, selected, workers)):
        sid = record["session_id"]
        folder = path / f"day-{index + 1:03d}"
        folder.mkdir()
        save_json(folder / "session.json", record)
        values = {}
        policies = policies_for(record, selected)
        if future and progress:
            progress(
                index, 0, 1, f"{record.get('condition', 'Replay')} / {workers} workers"
            )
        days = future.result() if future else None
        reference = "GA-Fair" if "GA-Fair" in policies else policies[0]
        for position, policy in enumerate(policies):
            if progress and days is None:
                scenario = record.get("condition", "Replay")
                progress(index, position, len(policies), f"{scenario} / {policy}")
            day = days[position] if days is not None else replay(record, policy)
            arrivals, rows = tables(record, policy, day.events)
            if policy == reference:
                requests.extend(arrivals)
            outcomes.extend(rows)
            result = dict(session_id=sid, **day.metrics())
            condition = record.get("condition", "session")
            result["condition"] = condition
            for d in day.decisions:
                initial = d.get("initial_fitness")
                improvement = (
                    d["final_fitness"] - initial if initial is not None else None
                )
                decisions.append(
                    dict(
                        session_id=sid,
                        policy=policy,
                        fitness_improvement=improvement,
                        **d,
                    )
                )
            bands = duration_groups(rows, sid, policy, condition)
            groups.extend(bands.values())
            result["long_completion_rate"] = bands["long"]["completion_rate"]
            short, long = (
                bands[name]["mean_wait_minutes"] for name in ("short", "long")
            )
            result["long_short_wait_gap"] = (
                long - short if None not in (long, short) else None
            )
            metrics.append(result)
            values[policy] = result
            save_json(folder / (policy + "_events.json"), day.events)
        for baseline in (p for p in policies if p != reference):
            for field in (
                f
                for f in result
                if f not in ("session_id", "policy", "arrivals", "condition")
            ):
                a, b = values[reference][field], values[baseline][field]
                if field in (
                    "mean_wait_minutes",
                    "excessive_wait_rate",
                ) and None not in (a, b):
                    conditions.append((condition, baseline, field, a - b))
                differences.append(
                    {
                        "session_id": sid,
                        "comparison": reference + " minus " + baseline,
                        "metric": field,
                        "absolute_difference": abs(a - b)
                        if None not in (a, b)
                        else None,
                        "relative_percent": 100 * (a - b) / b
                        if a is not None and b
                        else None,
                        "difference": a - b
                        if a is not None and b is not None
                        else None,
                    }
                )
    if not metrics:
        raise ValueError("A comparison needs at least one completed day")
    if progress:
        progress(index + 1, 0, 0, "Saving results")
    write_csv(
        path / "requests.csv",
        REQUEST_FIELDS,
        requests,
    )
    write_csv(
        path / "service_outcomes.csv",
        SERVICE_FIELDS,
        outcomes,
    )
    write_csv(path / "policy_metrics.csv", metrics[0].keys(), metrics)
    write_csv(
        path / "paired_differences.csv",
        (
            "session_id",
            "comparison",
            "metric",
            "absolute_difference",
            "relative_percent",
            "difference",
        ),
        differences,
    )
    save_json(
        path / "protocol.json",
        {
            "version": 6,
            "study_version": 2,
            "workers": workers,
            "python": platform.python_version(),
            "numpy": np.__version__,
            "platform": platform.platform(),
            "primary_endpoints": ["mean_wait_minutes", "excessive_wait_rate"],
            "unit_of_replication": "matched day",
            "interval": "paired percentile bootstrap 95%",
            "bootstrap_seed": 171,
            "bootstrap_samples": 2000,
            "search_seed": "Version 2 uses SeedSequence([seed, 2, minute, equipment index]) with sample, GA and Random streams",
        },
    )
    write_csv(path / "duration_groups.csv", groups[0].keys(), groups)
    write_csv(
        path / "decisions.csv",
        (
            "session_id",
            "policy",
            "minute",
            "waiting",
            "evaluations",
            "matched_budget",
            "improved",
            "seconds",
            "fitness_improvement",
            "duplicates_avoided",
            "initial_fitness",
            "final_fitness",
            "offspring",
            "offspring_improvements",
            "generations",
            "progression",
        ),
        decisions,
    )
    write_intervals(path, conditions)
    from modules.experiments.result_graphs import save_result_graphs

    if progress:
        progress(index + 1, 0, 0, "Drawing charts")
    save_result_graphs(path)
    return path
