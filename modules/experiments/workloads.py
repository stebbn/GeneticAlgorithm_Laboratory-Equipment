import numpy as np

from modules.config import DISRUPTIONS
from modules.scheduling.models import Arrival, QueueRequest
from modules.scheduling.monte_carlo import durations


def clock_minutes(value):
    hours, minutes = map(int, value.split(":"))
    if not (0 <= hours < 24 and 0 <= minutes < 60):
        raise ValueError("Enter a time as HH:MM")
    return hours * 60 + minutes


def workload(
    count,
    opening,
    closing,
    counts,
    seed,
    *,
    queue=False,
    pattern="uniform",
    short_ratio=0.5,
    duration_range=(30, 105),
    probability=None,
    magnitude=None,
):
    if count < 0 or closing <= opening:
        raise ValueError("Check request count and operating hours")

    if not counts or not 0 <= short_ratio <= 1:
        raise ValueError("Choose equipment and a short fraction between zero and one")
    lo, hi = duration_range
    if not 1 <= lo <= hi or (pattern in ("stress", "mixed") and (lo > 44 or hi < 91)):
        raise ValueError(
            "Mixed workloads need a duration range covering short and long jobs"
        )
    if probability is not None and not 0 <= probability <= 1:
        raise ValueError("Probability must be between zero and one")
    if magnitude is not None and not 0 <= magnitude[0] <= magnitude[1]:
        raise ValueError("Overrun fractions must be ordered and nonnegative")
    rng = np.random.default_rng([seed, 0])
    trace = []

    for i in range(1, count + 1):
        arrival = int(rng.integers(opening, closing))
        if pattern == "burst" and i <= count // 2:
            arrival = int(rng.integers(opening, min(closing, opening + 60)))
        if queue:
            equipment = str(rng.choice(list(counts)))
            lo, hi = duration_range
            duration = int(rng.integers(lo, hi + 1))
            if pattern in ("mixed", "stress"):
                short = (
                    rng.random() < short_ratio
                    if pattern == "mixed"
                    else i > max(1, round(count * (1 - short_ratio)))
                )
                duration = int(
                    rng.integers(lo, min(hi, 44) + 1)
                    if short
                    else rng.integers(max(lo, 91), hi + 1)
                )
                if pattern == "stress":
                    arrival = (
                        opening
                        if not short
                        else opening
                        + int(
                            (i - count * (1 - short_ratio))
                            * (closing - opening)
                            / max(1, count * short_ratio + 1)
                        )
                    )
                    arrival = min(closing - 1, max(opening, arrival))
            probability_range = (
                (0.55, 0.85) if pattern == "uncertain" else DISRUPTIONS["moderate"][1]
            )
            probability_value = (
                rng.uniform(*probability_range) if probability is None else probability
            )
            bounds = magnitude or (
                (0.20, 0.85) if pattern == "uncertain" else (0.10, 0.40)
            )
            r = QueueRequest(
                i, arrival, equipment, duration, float(probability_value), *bounds
            )
        else:
            r = Arrival(
                i,
                arrival,
                str(rng.choice(list(counts))),
                int(rng.integers(30, 106)),
                int(rng.integers(arrival, closing + 1)),
                int(rng.integers(1, 6)),
                float(rng.uniform(*DISRUPTIONS["moderate"][1])),
            )
        actual = int(durations(r, np.random.default_rng([seed, 1, i]), 1)[0])
        trace.append((r, actual))

    return sorted(trace, key=lambda pair: (pair[0].arrival, pair[0].id))
