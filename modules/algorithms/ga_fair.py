import numpy as np

from .genetic.evolution import evolve


def excess_penalty(wait, threshold, horizon):
    return (np.maximum(0, wait - threshold) / max(1, horizon - threshold)) ** 2


def order_requests(search):
    return evolve(search, make_fitness(search))


def make_fitness(search):
    fcfs, config, horizon = search.waiting, search.config, search.horizon
    closing, service, initial = search.closing, search.service, search.initial
    requests, machine_groups = search.requests, search.machine_groups
    threshold = config.prolonged_threshold(horizon)
    runs = config.monte_carlo_runs
    closing_wait = {r.id: closing - r.arrival for r in fcfs}
    closing_penalty = {
        uid: excess_penalty(wait, threshold, horizon)
        for uid, wait in closing_wait.items()
    }
    all_wait = runs * sum(closing_wait.values())
    all_penalty = runs * sum(closing_penalty.values())
    observations = len(fcfs) * runs

    def fair_score(ids):
        available = initial.copy()
        wait_sum, penalty_sum, finished = all_wait, all_penalty, 0
        for uid in ids:
            request = requests[uid]
            compatible = machine_groups[request.equipment]
            times = np.array([available[machine] for machine in compatible])
            first = times.argmin(axis=0)
            starts = times.min(axis=0)
            fits = starts + request.duration <= closing
            ends = starts + service[uid]
            for index, machine in enumerate(compatible):
                assigned = (first == index) & fits
                available[machine] = np.where(assigned, ends, available[machine])
            waits = np.where(fits, starts, closing) - request.arrival
            wait_sum -= np.where(fits, closing - starts, 0).sum()
            penalty_sum += (
                excess_penalty(waits, threshold, horizon).sum()
                - runs * closing_penalty[uid]
            )
            finished += np.count_nonzero(fits & (ends <= closing))
        return -(
            config.wait_weight * wait_sum / (observations * horizon)
            + config.starvation_weight * penalty_sum / observations
            + config.incomplete_weight * (1 - finished / observations)
        )

    return fair_score
