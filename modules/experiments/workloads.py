import numpy as np

from modules.config import DISRUPTIONS
from modules.scheduling.models import Arrival, QueueRequest, validate_service
from modules.scheduling.monte_carlo import durations


PROFILES = {
    "original": (0.0, 0.30),
    "balanced": (0.20, 0.30),
    "symmetric": (0.25, 0.25),
    "early-dominant": (0.40, 0.20),
    "overrun-dominant": (0.10, 0.50),
    "deterministic": (0.0, 0.0),
    "legacy": (0.0, None),
}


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
    profile="balanced",
    early_probability=None,
    reduction=(0.1, 0.4),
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
    default_early, default_late = PROFILES[profile]
    early = default_early if early_probability is None else early_probability
    late = default_late if probability is None else probability
    bounds = magnitude or (
        (0.20, 0.85)
        if pattern == "uncertain" and profile != "deterministic"
        else (0.10, 0.40)
    )
    max_late = 0.85 if pattern == "uncertain" else 0.35
    validate_service(early, max_late if late is None else late, reduction, bounds)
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
            sampled_late = rng.uniform(*probability_range)
            probability_value = sampled_late if late is None else late
            r = QueueRequest(
                i,
                arrival,
                equipment,
                duration,
                float(probability_value),
                *bounds,
                early,
                *reduction,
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
