from math import ceil

import numpy as np


def durations(request, rng, count, elapsed=0):
    d = request.duration
    lower, upper = (
        getattr(request, "overrun_min", 0.10),
        getattr(request, "overrun_max", 0.40),
    )
    if elapsed >= d:
        low = max(lower, elapsed / d - 1)
        return np.maximum(
            elapsed + 1, np.ceil(d * (1 + rng.uniform(min(low, upper), upper, count)))
        ).astype(int)
    extra = rng.uniform(lower, upper, count)
    return np.where(
        rng.random(count) < request.overrun_probability, np.ceil(d * (1 + extra)), d
    ).astype(int)


def estimated_availability(machines, running, now):
    ready = {m.id: now for m in machines}
    for machine, (r, start) in running.items():
        elapsed = now - start
        if elapsed < r.duration:
            # Mean rounded service, conditional on the observed elapsed time.
            extra = mean_overrun(r, 0) - r.duration
            total = r.duration + r.overrun_probability * extra
        else:
            total = mean_overrun(r, elapsed)
        ready[machine] = max(now + 1, start + ceil(total))
    return ready


def mean_overrun(request, elapsed):
    duration = getattr(request, "duration", request)
    low = max((1 + getattr(request, "overrun_min", 0.10)) * duration, elapsed)
    high = (1 + getattr(request, "overrun_max", 0.40)) * duration

    if low == high and low > elapsed:
        return ceil(low)
    if low >= high:
        return elapsed + 1

    def integral(x):
        whole = int(x)
        return whole * (whole + 1) / 2 + (x - whole) * (whole + 1)

    return (integral(high) - integral(low)) / (high - low)
