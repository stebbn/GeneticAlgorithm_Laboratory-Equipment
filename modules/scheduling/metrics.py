import numpy as np


def service_metrics(day, ids, prefix):
    estimates = np.array([day.requests[i].duration for i in ids])
    actual = np.array([day.actual[i] for i in ids])
    errors = actual - estimates
    values = {
        "count": len(ids),
        "saved_minutes": int(np.maximum(0, -errors).sum()),
        "additional_minutes": int(np.maximum(0, errors).sum()),
    }
    for name, mask in (
        ("early", errors < 0),
        ("normal", errors == 0),
        ("late", errors > 0),
    ):
        values[name + "_count"] = int(mask.sum())
        values[name + "_rate"] = float(mask.mean()) if len(ids) else None
    for name, data in (
        ("estimated", estimates),
        ("realized", actual),
        ("absolute_error", abs(errors)),
        ("signed_error", errors),
    ):
        values["mean_" + name] = float(data.mean()) if len(ids) else None
    return {prefix + "_" + key: value for key, value in values.items()}


def calculate_metrics(day):
    total = len(day.requests)
    completed = [e for e in day.events if e["event"] == "completed"]
    if day.queue:
        if day.now != day.closing:
            raise ValueError("Final metrics require a completed day")

        waits = np.array(
            [
                day.starts.get(i, day.closing) - r.arrival
                for i, r in day.requests.items()
            ]
        )
        threshold = day.config.prolonged_threshold(day.lab.minutes)
        busy = sum(
            min(day.actual[i], day.closing - start) for i, start in day.starts.items()
        )
        return {
            **service_metrics(day, list(day.requests), "generated"),
            **service_metrics(day, [e["request"] for e in completed], "observed"),
            "never_started_rate": (total - len(day.starts)) / total if total else None,
            "mean_squared_excess_wait": float(
                (np.maximum(0, waits - threshold) ** 2).mean()
            )
            if total
            else None,
            "median_wait_minutes": float(np.median(waits)) if total else None,
            "max_wait_minutes": int(waits.max()) if total else None,
            "p90_wait_minutes": float(np.percentile(waits, 90)) if total else None,
            "p95_wait_minutes": float(np.percentile(waits, 95)) if total else None,
            "wait_std": float(waits.std()) if total else None,
            "mean_excess_wait": float(np.maximum(0, waits - threshold).mean())
            if total
            else None,
            "excessive_wait_rate": float((waits > threshold).mean()) if total else None,
            "utilization": busy / (day.lab.minutes * len(day.lab.machines)),
            "unique_candidates": sum(d["evaluations"] for d in day.decisions),
            "fitness_evaluations": sum(d["evaluations"] for d in day.decisions),
            "average_decision_seconds": day.runtime / len(day.decisions)
            if day.decisions
            else None,
            "policy": day.policy,
            "arrivals": total,
            "completed": len(completed),
            "completion_rate": len(completed) / total if total else None,
            "mean_wait_minutes": day.waiting_minutes() / total if total else None,
            "starters": len(day.starts),
            "never_started": total - len(day.starts),
            "unfinished": len(day.starts) - len(completed),
            "scheduling_seconds": day.runtime,
            "calibration_seconds": sum(d["calibration_seconds"] for d in day.decisions),
            "peak_queue": max((d["waiting"] for d in day.decisions), default=0),
            "p95_decision_seconds": float(
                np.percentile([d["seconds"] for d in day.decisions], 95)
            )
            if day.decisions
            else None,
            "search_decisions": sum(d["evaluations"] > 0 for d in day.decisions),
            "improved_decisions": sum(d["improved"] for d in day.decisions),
        }

    timely = sum(e["time"] <= day.requests[e["request"]].deadline for e in completed)
    waits = [start - day.requests[i].arrival for i, start in day.starts.items()]

    return {
        "policy": day.policy,
        "arrivals": total,
        "on_time": timely,
        "completed": len(completed),
        "on_time_fraction": timely / total if total else None,
        "completion_rate": len(completed) / total if total else None,
        "mean_wait_minutes": sum(waits) / len(waits) if waits else None,
        "starters": len(waits),
        "never_started": sum(v == "never_started" for v in day.outcomes.values()),
        "unfinished": sum(v == "unfinished" for v in day.outcomes.values()),
        "scheduling_seconds": day.runtime,
    }
