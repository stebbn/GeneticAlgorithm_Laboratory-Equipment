"""Pair two full study outputs by workload, seed and policy."""

import csv
import json
from pathlib import Path
from statistics import mean

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from .exports import write_csv

FIELDS = (
    "mean_wait_minutes",
    "excessive_wait_rate",
    "mean_excess_wait",
    "mean_squared_excess_wait",
    "p95_wait_minutes",
    "max_wait_minutes",
    "long_completion_rate",
    "completion_rate",
    "never_started_rate",
    "utilization",
    "peak_queue",
    "scheduling_seconds",
    "calibration_seconds",
)


def load_run(folder):
    sessions = {}
    inputs = {}
    for path in folder.glob("day-*/session.json"):
        session = json.loads(path.read_text(encoding="utf8"))
        key = (session["generator"]["pattern"], session["seed"])
        if key in inputs:
            raise ValueError("Expected one session per workload and seed")
        sessions[session["session_id"]] = key
        requests = []
        for item in session["arrivals"]:
            request = item["request"]
            requests.append(
                tuple(
                    request[name] for name in ("id", "arrival", "equipment", "duration")
                )
            )
        inputs[key] = (
            session["machines"],
            session["opening"],
            session["closing"],
            requests,
        )
    with (folder / "policy_metrics.csv").open(encoding="utf-8-sig") as stream:
        metrics = {
            (*sessions[r["session_id"]], r["policy"]): r for r in csv.DictReader(stream)
        }
    return inputs, metrics


def compare_profiles(original, revised):
    inputs, before = load_run(original)
    revised_inputs, after = load_run(revised)
    if inputs != revised_inputs or before.keys() != after.keys():
        raise ValueError("Profiles require identical base days and policies")
    rng = np.random.default_rng(171)
    rows = []
    for pattern, policy in dict.fromkeys((p, method) for p, _, method in before):
        keys = [key for key in before if key[0] == pattern and key[2] == policy]
        for field in FIELDS:
            pairs = [
                (float(before[k][field]), float(after[k][field]))
                for k in keys
                if before[k][field] and after[k][field]
            ]
            if not pairs:
                continue
            differences = np.array([b - a for a, b in pairs])
            lower = upper = None
            if len(pairs) > 1:
                samples = rng.choice(differences, (2000, len(pairs)))
                lower, upper = np.quantile(samples.mean(axis=1), [0.025, 0.975])
            rows.append(
                dict(
                    workload=pattern,
                    policy=policy,
                    metric=field,
                    days=len(pairs),
                    original=mean(a for a, b in pairs),
                    revised=mean(b for a, b in pairs),
                    change=differences.mean(),
                    lower=lower,
                    upper=upper,
                )
            )
    write_csv(revised / "profile_comparison.csv", rows[0].keys(), rows)
    for pattern in dict.fromkeys(row["workload"] for row in rows):
        fig = Figure(figsize=(11, 7), layout="constrained")
        FigureCanvasAgg(fig)
        fig.suptitle(f"{pattern} | Paired daily averages by uncertainty profile")
        for ax, field, label in zip(
            fig.subplots(2, 2).flat,
            FIELDS[:2] + FIELDS[6:8],
            (
                "Mean wait (minutes)",
                "Excessive wait rate",
                "Long completion rate",
                "Completion rate",
            ),
        ):
            group = [
                r for r in rows if r["workload"] == pattern and r["metric"] == field
            ]
            x = np.arange(len(group))
            for key, offset, title in (
                ("original", -0.2, "Overrun only"),
                ("revised", 0.2, "With early returns"),
            ):
                ax.bar(x + offset, [r[key] for r in group], 0.4, label=title)
            ax.set_xticks(x, [r["policy"] for r in group], fontsize=8)
            ax.set_title(label)
            ax.margins(y=0.25)
            ax.legend(fontsize=8, ncols=2)
        fig.savefig(revised / f"profile-{pattern}.png", dpi=150)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("revised", type=Path)
    args = parser.parse_args()
    compare_profiles(args.original, args.revised)
