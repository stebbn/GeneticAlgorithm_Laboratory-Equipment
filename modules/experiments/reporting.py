from pathlib import Path

import numpy as np
import pandas as pd

from modules.scheduling.models import Schedule

METHODS = ("FCFS", "Buffered FCFS", "GA")
CONDITIONS = ["requests", "capacity", "disruption"]
LOWER_IS_BETTER = {
    "Deadline miss (%)",
    "Weighted tardiness (min)",
    "Cascade wait (min)",
    "Execution time (s)",
}


def save_timetable(schedule: Schedule, output: Path, method: str):
    columns = [
        "Request ID",
        "Equipment",
        "Machine",
        "Start",
        "End",
        "Buffer",
        "Urgency",
        "Deadline",
    ]
    rows = [
        (
            r.request.id,
            r.request.equipment,
            r.machine.id,
            r.start,
            r.end,
            r.buffer,
            r.request.urgency,
            r.request.deadline,
        )
        for r in schedule.reservations
    ]

    timetable = pd.DataFrame(rows, columns=columns).sort_values(["Machine", "Start"])
    waiting = pd.DataFrame(
        [
            (r.id, r.equipment, r.duration, r.urgency, r.deadline)
            for r in schedule.unscheduled
        ],
        columns=["Request ID", "Equipment", "Duration", "Urgency", "Deadline"],
    )

    name = method.lower().replace(" ", "_")
    timetable.to_csv(output / f"{name}_timetable.csv", index=False)
    waiting.to_csv(output / f"{name}_unscheduled.csv", index=False)


def summarize(output, rows, metrics):
    data = pd.DataFrame(rows)
    metrics = list(metrics) + ["Execution time (s)"]
    data.to_csv(output / "trials.csv", index=False)
    by_condition = data.groupby(CONDITIONS + ["method"])[metrics].agg(["mean", "std"])
    by_condition.columns = [f"{metric} {stat}" for metric, stat in by_condition.columns]
    by_condition.to_csv(output / "summary_by_condition.csv")
    grouped = data.groupby("method")[metrics]
    comparison = grouped.mean().T.reindex(columns=METHODS)
    comparison.to_csv(output / "comparison_mean.csv", index_label="Metric")
    grouped.std().T.reindex(columns=METHODS).to_csv(
        output / "comparison_std.csv", index_label="Metric"
    )
    improvements = []
    paired = data.set_index(["trial", "method"])
    for baseline, method in (
        ("FCFS", "Buffered FCFS"),
        ("FCFS", "GA"),
        ("Buffered FCFS", "GA"),
    ):
        before = paired.xs(baseline, level="method")
        after = paired.xs(method, level="method")
        for metric in metrics:
            difference = after[metric] - before[metric]
            change = -difference if metric in LOWER_IS_BETTER else difference
            relative = 100 * change / before[metric].replace(0, np.nan)
            for trial in difference.index:
                improvements.append(
                    {
                        "trial": trial,
                        "baseline": baseline,
                        "method": method,
                        "metric": metric,
                        "absolute_difference": difference[trial],
                        "improvement_pct": relative[trial],
                    }
                )

    changes = pd.DataFrame(improvements)
    changes.to_csv(output / "paired_differences.csv", index=False)
    stats = changes.groupby(["baseline", "method", "metric"])[
        ["absolute_difference", "improvement_pct"]
    ].agg(["mean", "std", "count"])
    stats.columns = [f"{metric}_{stat}" for metric, stat in stats.columns]
    stats.to_csv(output / "paired_summary.csv")
    return data, metrics, comparison
