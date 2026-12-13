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

    # Equipment queues are independent. Orders with the same prefix on one
    # equipment type share its machine release times and score contributions.
    def project(uid, available):
        request = requests[uid]
        compatible = machine_groups[request.equipment]
        if len(compatible) == 1:
            starts = available[0]
        else:
            times = np.asarray(available)
            first = times.argmin(axis=0)
            starts = times.min(axis=0)

        fits = starts + request.duration <= closing
        ends = starts + service[uid]
        if len(compatible) == 1:
            updated = (np.where(fits, ends, starts),)
        else:
            updated = tuple(
                np.where((first == index) & fits, ends, previous)
                for index, previous in enumerate(available)
            )
        waits = np.where(fits, starts, closing) - request.arrival
        saved = np.where(fits, closing - starts, 0).sum()
        penalty = (
            excess_penalty(waits, threshold, horizon).sum()
            - runs * closing_penalty[uid]
        )
        completed = np.count_nonzero(fits & (ends <= closing))
        return updated, saved, penalty, completed

    initial_times = {
        kind: tuple(initial[machine] for machine in machines)
        for kind, machines in machine_groups.items()
    }
    projections = {}

    def fair_score(ids):
        available = initial_times.copy()
        prefixes = {}
        wait_sum, penalty_sum, finished = all_wait, all_penalty, 0
        for uid in ids:
            kind = requests[uid].equipment
            prefix = prefixes.get(kind, ()) + (uid,)
            prefixes[kind] = prefix
            if prefix not in projections:
                projections[prefix] = project(uid, available[kind])
            available[kind], saved, penalty, completed = projections[prefix]
            wait_sum -= saved
            penalty_sum += penalty
            finished += completed

        if not search.fair:
            return all_wait - wait_sum, finished
        return -(
            config.wait_weight * wait_sum / (observations * horizon)
            + config.starvation_weight * penalty_sum / observations
            + config.incomplete_weight * (1 - finished / observations)
        )

    return fair_score
