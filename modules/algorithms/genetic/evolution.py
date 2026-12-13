import numpy as np

from .fitness import FitnessCache
from .operators import order_crossover, swap_mutation, tournament_selection


def evolve(search, evaluate, calibrate=False):
    score = FitnessCache(evaluate)
    config, queue = search.config, search.queue
    rng = np.random.default_rng(search.search_seed)
    base = tuple(search.requests)
    population = search.seeds.copy()
    starting_score = max(map(score, population)) if queue else None
    while len(population) < config.population_size:
        population.append(tuple(rng.permutation(base)))
    history = []
    for generation in range(config.generations + 1):
        ranked = sorted(population, key=score, reverse=True)
        if queue:
            history.append(score(ranked[0]) if search.fair else score(ranked[0])[0])
        if generation == config.generations:
            best = ranked[0]
            if calibrate:
                return len(score.scores), starting_score
            if queue and search.stats is not None:
                search.stats.update(
                    duplicates_avoided=score.hits,
                    generations=generation,
                    initial_fitness=history[0],
                    final_fitness=history[-1],
                    progression=" ".join(map(str, history)),
                    evaluations=len(score.scores),
                    matched_budget=len(score.scores),
                    improved=int(score(best) > starting_score),
                )
            return best
        population = ranked[: config.elite_count]
        while len(population) < config.population_size:
            child = tournament_selection(ranked, score, rng, config)
            if rng.random() < config.crossover_rate:
                child = order_crossover(
                    child, tournament_selection(ranked, score, rng, config), rng
                )
            if rng.random() < config.mutation_rate:
                child = swap_mutation(child, rng)
            population.append(child)
