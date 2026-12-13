import numpy as np

from modules.config import DEFAULT_EARLY, DEFAULT_LATE, DURATION_CHANGE
from modules.scheduling.models import QueueRequest, validate_service
from modules.scheduling.monte_carlo import durations

PROFILES = {
    "original": (0.0, DEFAULT_LATE),
    "balanced": (DEFAULT_EARLY, DEFAULT_LATE),
    "symmetric": (0.25, 0.25),
    "early-dominant": (0.40, 0.20),
    "overrun-dominant": (0.10, 0.50),
    "deterministic": (0.0, 0.0),
}


def workload(
    count,
    opening,
    closing,
    counts,
    seed,
    *,
    pattern="uniform",
    short_ratio=0.5,
    duration_range=(30, 105),
    probability=None,
    magnitude=None,
    profile="balanced",
    early_probability=None,
    reduction=DURATION_CHANGE,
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
    default_early, default_late = PROFILES[profile]
    early = default_early if early_probability is None else early_probability
    late = default_late if probability is None else probability
    bounds = magnitude or (
        (0.20, 0.85)
        if pattern == "uncertain" and profile != "deterministic"
        else DURATION_CHANGE
    )

    validate_service(early, late, reduction, bounds)
    rng = np.random.default_rng([seed, 0])
    configurations = np.random.default_rng([seed, 4])
    trace = []

    for i in range(1, count + 1):
        arrival = int(rng.integers(opening, closing))
        equipment = str(rng.choice(list(counts)))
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
        # Maintain the random stream used by the published Version 2 workloads.
        rng.random()
        r = QueueRequest(
            i,
            arrival,
            equipment,
            duration,
            late,
            *bounds,
            early,
            *reduction,
            configuration=str(configurations.choice(["UV", "Visible"]))
            if equipment == "Spectrophotometer"
            else "default",
        )
        actual = int(durations(r, np.random.default_rng([seed, 1, i]), 1)[0])
        trace.append((r, actual))

    return sorted(trace, key=lambda pair: (pair[0].arrival, pair[0].id))
