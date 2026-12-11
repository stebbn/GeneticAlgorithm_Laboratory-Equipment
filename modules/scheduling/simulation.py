from dataclasses import dataclass

import numpy as np

from modules.config import Weights
from modules.scheduling.models import Lab, Request, Schedule


@dataclass(frozen=True)
class Scenarios:
    columns: dict[int, int]
    attends: np.ndarray
    durations: np.ndarray


def sample_scenarios(requests: tuple[Request, ...], runs: int, seed: int) -> Scenarios:
    if runs < 1:
        raise ValueError("At least one scenario is required")

    requests = sorted(requests, key=lambda request: request.id)
    rng = np.random.default_rng(seed)
    shape = (runs, len(requests))

    attends = rng.random(shape) < [r.show_probability for r in requests]
    overruns = rng.random(shape) < [r.overrun_probability for r in requests]
    durations = np.asarray([r.duration for r in requests]) * (
        1 + overruns * rng.uniform(0.10, 0.40, shape)
    )

    return Scenarios({r.id: i for i, r in enumerate(requests)}, attends, durations)


@dataclass
class Simulation:
    utilization: np.ndarray
    weighted_on_time: np.ndarray
    normalized_wait: np.ndarray
    incomplete_ratio: np.ndarray
    deadline_miss: np.ndarray
    tardiness: np.ndarray
    cascade_wait: np.ndarray
    completion: np.ndarray
    attending_completion: np.ndarray

    def fitness(self, weights: Weights) -> float:
        return float(
            np.mean(
                weights.alpha * self.utilization
                + weights.beta * self.weighted_on_time
                - weights.gamma * self.normalized_wait
                - weights.delta * self.incomplete_ratio
            )
        )

    def metrics(self) -> dict[str, float]:
        return {
            "Utilization (%)": float(self.utilization.mean() * 100),
            "Deadline miss (%)": float(self.deadline_miss.mean() * 100),
            "Weighted tardiness (min)": float(self.tardiness.mean()),
            "Cascade wait (min)": float(self.cascade_wait.mean()),
            "Completion (%)": float(self.completion.mean() * 100),
            "Attendance-adjusted completion (%)": float(
                self.attending_completion.mean() * 100
            ),
        }


def ratio(numerator, denominator):
    return np.divide(
        numerator,
        denominator,
        out=np.zeros_like(numerator, dtype=float),
        where=np.asarray(denominator) > 0,
    )


def simulate(
    schedule: Schedule, requests: tuple[Request, ...], lab: Lab, scenarios: Scenarios
) -> Simulation:
    runs = scenarios.attends.shape[0]
    available = {machine.id: np.zeros(runs) for machine in lab.machines}

    productive = np.zeros(runs)
    wait = np.zeros(runs)
    started = np.zeros(runs, dtype=int)
    completed = np.zeros(runs, dtype=int)
    on_time = np.zeros(runs, dtype=int)
    weighted_on_time = np.zeros(runs, dtype=int)
    tardiness = np.zeros(runs)

    attends = scenarios.attends.sum(axis=1)
    urgency = np.zeros(len(requests), dtype=int)
    for request in requests:
        urgency[scenarios.columns[request.id]] = request.urgency**2

    # Decoder emits each machine's reservations in chronological order.
    for reservation in schedule.reservations:
        request = reservation.request
        col = scenarios.columns[request.id]
        machine_time = available[reservation.machine.id]

        start = np.maximum(reservation.start, machine_time)
        starts = scenarios.attends[:, col] & (start < lab.minutes)
        end = start + scenarios.durations[:, col]
        finishes = starts & (end <= lab.minutes)
        meets_deadline = finishes & (end <= request.deadline)

        machine_time[starts] = end[starts]

        productive += np.where(starts, np.minimum(end, lab.minutes) - start, 0)
        wait += np.where(starts, start - reservation.start, 0)

        started += starts
        completed += finishes
        on_time += meets_deadline
        weighted_on_time += meets_deadline * urgency[col]
        tardiness += np.where(
            finishes, np.maximum(end - request.deadline, 0) * urgency[col], 0
        )

    return Simulation(
        ratio(productive, len(lab.machines) * lab.minutes),
        ratio(weighted_on_time, scenarios.attends @ urgency),
        ratio(wait, attends * lab.minutes),
        ratio(attends - completed, attends),
        ratio(attends - on_time, attends),
        tardiness,
        ratio(wait, started),
        ratio(completed, len(requests)),
        ratio(completed, attends),
    )
