from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from modules.algorithms import (
    aging_spt,
    edf,
    fcfs,
    ga_fair,
    ga_wait,
    random_search,
    spt,
)
from modules.config import GAConfig

from .dispatch import decode_live
from .monte_carlo import durations, estimated_availability

ALGORITHMS = {
    "FCFS": fcfs.order_requests,
    "SPT": spt.order_requests,
    "Aging-SPT": aging_spt.order_requests,
    "GA-Wait": ga_wait.order_requests,
    "GA-Fair": ga_fair.order_requests,
    "Random": random_search.order_requests,
}
QUEUE_POLICIES = tuple(ALGORITHMS)


@dataclass
class Search:
    """Public queue state and shared Monte Carlo samples for one decision."""

    waiting: list
    requests: dict
    machine_groups: dict
    service: dict
    initial: dict
    closing: int
    horizon: int
    config: GAConfig
    queue: bool
    fair: bool
    seed: int
    now: int
    search_seed: np.random.SeedSequence
    seeds: list
    decode: Callable
    stats: dict | None


def plan(
    method,
    waiting,
    machines,
    running,
    now,
    closing,
    seed,
    config,
    queue=False,
    stats=None,
    horizon=None,
):
    """running maps machine ID to (public request, actual start), never actual end."""

    ready = estimated_availability(machines, running, now)
    horizon = closing if horizon is None else horizon
    if method in ("FCFS", "SPT", "Aging-SPT", "EDF"):
        order_requests = edf.order_requests if method == "EDF" else ALGORITHMS[method]
        return decode_live(
            order_requests(waiting, now, config.aging_constant),
            machines,
            ready,
            closing,
        )

    arrival_order = fcfs.order_requests(waiting)
    priority = (
        spt.order_requests(arrival_order)
        if queue
        else edf.order_requests(arrival_order)
    )
    aging = aging_spt.order_requests(arrival_order, now, config.aging_constant)
    fair = queue and method in ("GA", "GA-Fair", "Random")
    earliest = ready.copy()
    if queue and config.shared_projection:
        for machine in running:
            earliest[machine] = now + 1
    feasible = [
        r
        for r in arrival_order
        if any(
            m.equipment == r.equipment and earliest[m.id] + r.duration <= closing
            for m in machines
        )
    ]
    if max(Counter(r.equipment for r in feasible).values(), default=0) <= 1:
        return decode_live(feasible, machines, ready, closing)

    planning_seed, search_seed = np.random.SeedSequence([seed, 2, now]).spawn(2)
    rng = np.random.default_rng(planning_seed)
    runs = config.monte_carlo_runs
    service = {r.id: durations(r, rng, runs) for r in arrival_order}
    initial = {m.id: np.full(runs, now) for m in machines}
    for machine, (r, start) in sorted(running.items()):
        initial[machine] = start + durations(r, rng, runs, now - start)

    equipment_types = {r.equipment for r in feasible}
    machine_groups = {
        equipment: sorted(m.id for m in machines if m.equipment == equipment)
        for equipment in equipment_types
    }
    requests = {r.id: r for r in feasible}

    def decode(ids):
        return decode_live((requests[i] for i in ids), machines, ready, closing)

    base = tuple(requests)
    population = [base, tuple(r.id for r in priority if r.id in requests)]
    if queue:
        population.append(tuple(r.id for r in aging if r.id in requests))
    population = population[: config.population_size]

    search = Search(
        waiting=arrival_order,
        requests=requests,
        machine_groups=machine_groups,
        service=service,
        initial=initial,
        closing=closing,
        horizon=horizon,
        config=config,
        queue=queue,
        fair=fair,
        seed=seed,
        now=now,
        search_seed=search_seed,
        seeds=population,
        decode=decode,
        stats=stats,
    )
    if method == "GA":
        method = "GA-Fair" if queue else "GA-Wait"
    return decode(ALGORITHMS[method](search))
