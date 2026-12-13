from math import ceil

import numpy as np


def early_distribution(request, elapsed):
    """Surviving mass and upper reduction given rounded service > elapsed."""
    low, high = request.early_min, request.early_max
    if elapsed == 0:
        return request.early_return_probability, high
    if low == high:
        survives = ceil(request.duration * (1 - low)) > elapsed
        return request.early_return_probability * survives, high
    limit = min(high, max(low, 1 - elapsed / request.duration))
    return request.early_return_probability * (limit - low) / (high - low), limit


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
    # One shared uniform for magnitude and one for outcome. Late draws occupy
    # the same interval in the overrun-only and early-return experiments.
    fraction = rng.random(count)
    draw = rng.random(count)
    late = request.overrun_probability
    extra = lower + (upper - lower) * fraction
    if not getattr(request, "early_return_probability", 0):
        return np.where(draw < late, np.ceil(d * (1 + extra)), d).astype(int)

    early, limit = early_distribution(request, elapsed)
    normal = max(0, 1 - (late + request.early_return_probability))
    draw *= late + normal + early
    reduction = request.early_min + (limit - request.early_min) * fraction
    shorter = np.maximum(elapsed + 1, np.ceil(d * (1 - reduction)))
    return np.where(
        draw < late, np.ceil(d * (1 + extra)), np.where(draw < late + early, shorter, d)
    ).astype(int)


def expected_total(request, elapsed):
    d = request.duration
    if elapsed >= d:
        return mean_overrun(request, elapsed)
    late = request.overrun_probability
    late_mean = mean_overrun(request, 0)
    if not getattr(request, "early_return_probability", 0):
        return d + late * (late_mean - d)
    early, limit = early_distribution(request, elapsed)
    normal = max(0, 1 - (late + request.early_return_probability))
    mass = early + normal + late
    if not mass:
        return elapsed + 1
    low = d * (1 - limit)
    high = d * (1 - request.early_min)
    early_mean = max(1, rounded_mean(low, high))
    return (early * early_mean + normal * d + late * late_mean) / mass


def estimated_availability(machines, running, now):
    ready = {m.id: now for m in machines}
    for machine, (r, start) in running.items():
        elapsed = now - start
        total = expected_total(r, elapsed)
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

    return rounded_mean(low, high)


def rounded_mean(low, high):
    if low >= high:
        return ceil(high)

    def integral(x):
        whole = int(x)
        return whole * (whole + 1) / 2 + (x - whole) * (whole + 1)

    return (integral(high) - integral(low)) / (high - low)
