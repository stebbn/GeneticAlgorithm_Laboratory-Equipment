"""Generate, compare and replay matched online laboratory days."""

import json
from dataclasses import asdict
from pathlib import Path

from modules.config import CAPACITIES, GAConfig
from modules.scheduling.live_day import LiveDay
from modules.scheduling.models import Lab
from modules.scheduling.rolling import Arrival

from .workloads import clock_minutes, workload


def compare(output, seed, count, opening, closing, config, replay=None):
    output = Path(output)
    if replay:
        source = Path(replay)
        settings = json.loads((source / "configuration.json").read_text())
        seed, opening, closing = (settings[k] for k in ("seed", "opening", "closing"))
        counts, config = settings["machines"], GAConfig(**settings["ga"])
        records = json.loads((source / "arrivals.json").read_text())
        trace = [(Arrival(**row["request"]), row["actual_minutes"]) for row in records]
    else:
        counts = CAPACITIES["limited"]
        trace = workload(count, opening, closing, counts, seed)

    settings = {
        "seed": seed,
        "opening": opening,
        "closing": closing,
        "machines": counts,
        "ga": asdict(config),
    }
    output.mkdir(parents=True, exist_ok=True)

    def save(name, data):
        (output / name).write_text(json.dumps(data, indent=2), encoding="utf-8")

    save("configuration.json", settings)
    save(
        "arrivals.json", [{"request": asdict(r), "actual_minutes": a} for r, a in trace]
    )
    metrics = []

    for policy in ("GA", "FCFS", "EDF"):
        day = LiveDay(
            Lab.from_counts(counts, closing - opening),
            opening,
            seed,
            policy,
            config,
            trace,
        )
        day.advance(closing)
        metrics.append(day.metrics())
        save(policy.lower() + "_events.json", day.events)
    save("metrics.json", metrics)
    return metrics
