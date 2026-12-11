import unittest

import numpy as np

from modules.config import Weights
from modules.scheduling.models import Lab, Request
from modules.scheduling.scheduler import decode
from modules.scheduling.simulation import Scenarios, sample_scenarios, simulate


class SimulationTests(unittest.TestCase):
    def test_overrun_wait_closing_and_metric_arithmetic(self):
        lab = Lab.from_counts({"P": 1}, 100)
        requests = (
            Request(9, 1, "P", 40, 45, 2, 1, 1),
            Request(2, 2, "P", 40, 90, 1, 1, 1),
            Request(7, 3, "P", 20, 100, 3, 1, 1),
            Request(5, 4, "P", 10, 100, 2, 1, 0),
            Request(1, 5, "P", 10, 100, 5, 1, 0),
        )
        order = tuple(r.id for r in requests)
        scenarios = Scenarios(
            {1: 0, 2: 1, 5: 2, 7: 3, 9: 4},
            np.array([[True, True, True, True, True]]),
            np.array([[10, 48, 10, 24, 52]]),
        )
        schedule = decode(order, requests, lab, buffered=False)
        day = simulate(schedule, requests, lab, scenarios)
        self.assertEqual(
            day.metrics(),
            {
                "Utilization (%)": 100.0,
                "Deadline miss (%)": 100.0,
                "Weighted tardiness (min)": 38.0,
                "Cascade wait (min)": 6.0,
                "Completion (%)": 40.0,
                "Attendance-adjusted completion (%)": 40.0,
            },
        )
        self.assertAlmostEqual(day.fitness(Weights()), (1 - 12 / 500 - 3 / 5) / 4)

        buffered = decode(order, requests, lab, buffered=True)
        self.assertEqual([r.request.id for r in buffered.reservations], [9, 2])
        buffered_day = simulate(buffered, requests, lab, scenarios)
        self.assertEqual(buffered_day.cascade_wait[0], 1)
        self.assertEqual(buffered_day.incomplete_ratio[0], 0.6)

        spill = Scenarios(
            scenarios.columns, scenarios.attends, np.array([[10, 50, 10, 24, 52]])
        )
        clipped = simulate(schedule, requests, lab, spill)
        self.assertEqual(clipped.utilization[0], 1)
        self.assertEqual(clipped.completion[0], 0.2)

    def test_no_show_keeps_slot_and_empty_denominators(self):
        lab = Lab.from_counts({"P": 1}, 100)
        requests = (
            Request(1, 1, "P", 40, 100, 1, 0, 0),
            Request(2, 2, "P", 40, 65, 3, 1, 0),
        )
        plan = decode((1, 2), requests, lab, buffered=False)
        day = simulate(plan, requests, lab, sample_scenarios(requests, 4, 17))
        self.assertEqual(day.metrics()["Utilization (%)"], 40)
        self.assertEqual(day.metrics()["Deadline miss (%)"], 100)
        self.assertEqual(day.metrics()["Completion (%)"], 50)
        self.assertEqual(day.metrics()["Attendance-adjusted completion (%)"], 100)
        empty = simulate(
            decode((), (), lab, buffered=False), (), lab, sample_scenarios((), 2, 7)
        )
        self.assertEqual(empty.fitness(Weights()), 0)
        self.assertTrue(all(value == 0 for value in empty.metrics().values()))

    def test_early_delay_is_absorbed(self):
        lab = Lab.from_counts({"P": 1}, 140)
        requests = (
            Request(1, 1, "P", 40, 100, 1, 1, 1),
            Request(2, 2, "P", 40, 100, 3, 1, 0),
        )
        scenarios = Scenarios(
            {1: 0, 2: 1}, np.array([[True, True]]), np.array([[48, 40]])
        )
        day = simulate(
            decode((1, 2), requests, lab, buffered=True), requests, lab, scenarios
        )
        self.assertEqual(day.cascade_wait[0], 0)
        self.assertAlmostEqual(day.utilization[0], 88 / 140)
        self.assertEqual(day.weighted_on_time[0], 1)

    def test_reproducible_request_indexed_sampling(self):
        requests = (
            Request(33, 1, "P", 40, 100, 1, 0, 1),
            Request(11, 2, "P", 40, 100, 3, 1, 0),
        )
        first = sample_scenarios(requests, 20, 7)
        second = sample_scenarios(requests[::-1], 20, 7)
        np.testing.assert_array_equal(first.attends, second.attends)
        np.testing.assert_array_equal(first.durations, second.durations)
        col = first.columns[33]
        self.assertTrue(np.all(~first.attends[:, col]))
        self.assertTrue(
            np.all((first.durations[:, col] >= 44) & (first.durations[:, col] <= 56))
        )
        self.assertTrue(np.all(first.durations[:, first.columns[11]] == 40))
