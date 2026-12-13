from time import perf_counter

import numpy as np

from .ga_fair import make_fitness
from .genetic.evolution import evolve
from .genetic.fitness import FitnessCache


def order_requests(search):
    evaluate = make_fitness(search)
    start = perf_counter()
    budget, initial = evolve(search, evaluate, calibrate=True)  # type: ignore
    if search.stats is not None:
        search.stats["calibration_seconds"] = perf_counter() - start
    rng = np.random.default_rng([search.seed, 3, search.now])
    score = FitnessCache(evaluate)
    for order in search.seeds:
        score(order)
    base = tuple(search.requests)
    while len(score.scores) < budget:
        score(tuple(rng.permutation(base)))
    best = max(score.scores, key=score.scores.get)  # type: ignore
    if search.stats is not None:
        search.stats.update(
            duplicates_avoided=score.hits,
            generations=0,
            initial_fitness=initial,
            final_fitness=score.scores[best],
            progression="",
            evaluations=budget,
            matched_budget=budget,
            improved=int(score.scores[best] > initial),
        )
    return best
