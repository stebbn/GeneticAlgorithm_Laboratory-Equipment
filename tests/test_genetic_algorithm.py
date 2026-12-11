import unittest

import numpy as np

from modules.config import GAConfig
from modules.experiments.dataset import generate_requests
from modules.scheduling.genetic_algorithm import optimize, order_crossover, swap_mutation
from modules.scheduling.models import Lab
from modules.scheduling.scheduler import decode, fcfs_order
from modules.scheduling.simulation import sample_scenarios, simulate


class GeneticAlgorithmTests(unittest.TestCase):
    def test_genetic_operators_preserve_permutations(self):
        rng = np.random.default_rng(7)

        for size in (0, 1, 2, 12):
            first = tuple(range(1, size + 1))

            for _ in range(20):
                second = tuple(rng.permutation(first))
                child = order_crossover(first, second, rng)
                self.assertCountEqual(child, first)
                mutated = swap_mutation(child, rng)
                self.assertCountEqual(mutated, first)

                if size >= 2:
                    self.assertEqual(sum(a != b for a, b in zip(child, mutated)), 2)

    def test_same_order_same_buffers_same_outcomes(self):
        lab = Lab.from_counts({"P": 2, "M": 1})
        requests = generate_requests(12, ("P", "M"), 17)
        training = sample_scenarios(requests, 8, 21)

        result = optimize(
            requests,
            lab,
            training,
            10,
            GAConfig(population_size=1, tournament_size=1, generations=0),
        )

        self.assertEqual(result.chromosome, fcfs_order(requests))
        buffered = decode(fcfs_order(requests), requests, lab, buffered=True)
        self.assertEqual(buffered, result.schedule)
        test = sample_scenarios(requests, 8, 22)

        self.assertEqual(
            simulate(buffered, requests, lab, test).metrics(),
            simulate(result.schedule, requests, lab, test).metrics(),
        )

    def test_reproducible_search_and_elitism(self):
        lab = Lab.from_counts({"P": 1, "M": 1})
        requests = generate_requests(18, ("P", "M"), 17)
        self.assertEqual(requests, generate_requests(18, ("P", "M"), 17))

        scenarios = sample_scenarios(requests, 12, 27)
        config = GAConfig(population_size=8, generations=5)

        first = optimize(requests, lab, scenarios, 15, config)
        self.assertEqual(first, optimize(requests, lab, scenarios, 15, config))

        scores = [row["best_fitness"] for row in first.history]

        self.assertEqual(scores, sorted(scores))
        self.assertEqual(len(scores), config.generations + 1)
