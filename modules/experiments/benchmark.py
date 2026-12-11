import json
from dataclasses import asdict
from itertools import product
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from modules.config import (
    CAPACITIES,
    DEADLINES,
    DISRUPTIONS,
    LAB_MINUTES,
    VOLUMES,
    GAConfig,
    Weights,
)
from modules.experiments.dataset import generate_requests
from modules.scheduling.genetic_algorithm import optimize
from modules.scheduling.models import Lab
from modules.experiments.reporting import METHODS, save_timetable, summarize
from modules.scheduling.scheduler import decode, fcfs_order
from modules.scheduling.simulation import sample_scenarios, simulate


def run_benchmark(
    output: Path,
    seed: int,
    repetitions: int,
    testing_runs: int,
    config: GAConfig,
    weights: Weights,
    *,
    quick: bool,
    custom=None,
    progress=print,
):
    from modules.experiments.visualization import save_charts

    if repetitions < 1 or testing_runs < 1:
        raise ValueError("Repetitions and testing runs must be positive")

    output.mkdir(parents=True, exist_ok=True)
    capacities = ("limited",) if quick else tuple(CAPACITIES)
    seeds = np.random.SeedSequence(seed)
    conditions = list(product(VOLUMES, capacities, DISRUPTIONS, range(repetitions)))
    if custom is not None:
        conditions = [
            (len(custom[0]), "custom", "custom", i) for i in range(repetitions)
        ]
    streams = seeds.spawn(len(conditions))
    rows = []
    for trial, ((count, capacity, disruption, repetition), stream) in enumerate(
        zip(conditions, streams)
    ):
        dataset_seed, train_seed, test_seed, ga_seed = [
            int(child.generate_state(1)[0]) for child in stream.spawn(4)
        ]

        if custom is None:
            lab = Lab.from_counts(CAPACITIES[capacity])
            show, overrun = DISRUPTIONS[disruption]
            requests = generate_requests(
                count,
                tuple(CAPACITIES[capacity]),
                dataset_seed,
                show_range=show,
                overrun_range=overrun,
            )
        else:
            requests, lab = custom
            dataset_seed = None

        train = sample_scenarios(requests, config.monte_carlo_runs, train_seed)
        test = sample_scenarios(requests, testing_runs, test_seed)

        schedules = {}
        for method in METHODS:
            start = perf_counter()
            if method == "GA":
                result = optimize(requests, lab, train, ga_seed, config, weights)
                schedule = result.schedule
            else:
                schedule = decode(
                    fcfs_order(requests),
                    requests,
                    lab,
                    buffered=method == "Buffered FCFS",
                )

            elapsed = perf_counter() - start
            schedules[method] = schedule
            metrics = simulate(schedule, requests, lab, test).metrics()
            rows.append(
                {
                    "trial": trial,
                    "repetition": repetition + 1,
                    "requests": count,
                    "capacity": capacity,
                    "disruption": disruption,
                    "method": method,
                    "dataset_seed": dataset_seed,
                    "training_seed": train_seed,
                    "testing_seed": test_seed,
                    "ga_seed": ga_seed,
                    **metrics,
                    "Execution time (s)": elapsed,
                }
            )

        directory = output / "trials" / f"{trial:03d}"
        directory.mkdir(parents=True, exist_ok=True)
        history = pd.DataFrame(result.history)
        for target in [directory, output] if trial == 0 else [directory]:
            pd.DataFrame([asdict(r) for r in requests]).to_csv(
                target / "demo_requests.csv", index=False
            )
            for method, schedule in schedules.items():
                save_timetable(schedule, target, method)
            history.to_csv(target / "ga_fitness.csv", index=False)
        if trial == 0:
            example = (lab, schedules, history)
        progress(
            f"Trial {trial + 1}/{len(conditions)} | {count} requests | {capacity} | {disruption}"
        )

    data, metrics, comparison = summarize(output, rows, metrics)
    save_charts(output, *example, data, metrics, METHODS)
    metadata = {
        "mode": "custom" if custom else ("quick" if quick else "comprehensive"),
        "seed": seed,
        "repetitions": repetitions,
        "testing_runs": testing_runs,
        "ga": asdict(config),
        "weights": asdict(weights),
        "lab_minutes": custom[1].minutes if custom else LAB_MINUTES,
        "request_counts": [len(custom[0])] if custom else VOLUMES,
    }
    if custom:
        metadata["machines"] = [asdict(machine) for machine in custom[1].machines]
    else:
        metadata.update(
            capacity_counts={k: CAPACITIES[k] for k in capacities},
            disruption_probability_ranges=DISRUPTIONS,
            deadline_range=DEADLINES,
        )
    (output / "configuration.json").write_text(json.dumps(metadata, indent=2))
    return comparison
