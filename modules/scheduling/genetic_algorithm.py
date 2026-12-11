from dataclasses import dataclass

import numpy as np

from modules.config import GAConfig, Weights
from modules.scheduling.models import Lab, Request, Schedule
from modules.scheduling.scheduler import decode, fcfs_order
from modules.scheduling.simulation import Scenarios, simulate


def order_crossover(
    first: tuple[int, ...], second: tuple[int, ...], rng: np.random.Generator
) -> tuple[int, ...]:
    if len(first) < 2:
        return first

    left, right = sorted(rng.choice(len(first), size=2, replace=False))
    stop = right + 1

    segment = first[left:stop]
    kept = set(segment)
    fill = tuple(gene for gene in second[stop:] + second[:stop] if gene not in kept)
    suffix_size = len(first) - stop

    return fill[suffix_size:] + segment + fill[:suffix_size]


def swap_mutation(order: tuple[int, ...], rng: np.random.Generator) -> tuple[int, ...]:
    if len(order) < 2:
        return order

    first, second = rng.choice(len(order), size=2, replace=False)
    child = list(order)
    child[first], child[second] = child[second], child[first]

    return tuple(child)


@dataclass
class GAResult:
    chromosome: tuple[int, ...]
    schedule: Schedule
    fitness: float
    history: list[dict[str, float]]


def optimize(
    requests: tuple[Request, ...],
    lab: Lab,
    scenarios: Scenarios,
    seed: int,
    config: GAConfig = GAConfig(),
    weights: Weights = Weights(),
) -> GAResult:
    if not (
        1 <= config.elite_count <= config.population_size
        and 1 <= config.tournament_size <= config.population_size
        and config.generations >= 0
        and 0 <= config.mutation_rate <= 1
        and 0 <= config.crossover_rate <= 1
    ):
        raise ValueError("Invalid GA configuration")

    rng = np.random.default_rng(seed)
    baseline = fcfs_order(requests)
    population = [baseline]
    population.extend(
        tuple(int(gene) for gene in rng.permutation(baseline))
        for _ in range(config.population_size - 1)
    )

    cache: dict[tuple[int, ...], float] = {}
    history = []

    for generation in range(config.generations + 1):
        for order in population:
            if order not in cache:
                schedule = decode(order, requests, lab, buffered=True)
                cache[order] = simulate(schedule, requests, lab, scenarios).fitness(
                    weights
                )

        ranked = sorted(population, key=cache.__getitem__, reverse=True)
        best = ranked[0]

        history.append(
            {
                "generation": generation,
                "best_fitness": cache[best],
                "average_fitness": sum(cache[order] for order in population)
                / len(population),
            }
        )

        if generation == config.generations:
            break

        def tournament():
            indices = rng.choice(
                len(population), size=config.tournament_size, replace=False
            )
            return max((population[index] for index in indices), key=cache.__getitem__)

        next_population = ranked[: config.elite_count]
        while len(next_population) < config.population_size:
            child = tournament()
            if rng.random() < config.crossover_rate:
                child = order_crossover(child, tournament(), rng)
            if rng.random() < config.mutation_rate:
                child = swap_mutation(child, rng)
            next_population.append(child)

        population = next_population

    return GAResult(
        best, decode(best, requests, lab, buffered=True), cache[best], history
    )
