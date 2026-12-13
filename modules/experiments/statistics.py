import numpy as np

from .exports import write_csv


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
