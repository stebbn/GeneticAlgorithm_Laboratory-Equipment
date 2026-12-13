import unittest
from dataclasses import replace
from itertools import permutations

import numpy as np

from modules.algorithms.search import (
    order_crossover,
    swap_mutation,
)
from modules.config import DEFAULT_GA
from modules.experiments.sessions import replay, snapshot, tables
from modules.scheduling.live_day import LiveDay
from modules.scheduling.models import Lab, QueueRequest
from modules.scheduling.projection import POLICIES


def simulate(jobs, policy, horizon=240, threshold=60, counts=None):
    trace = [
        (
            QueueRequest(i, minute, equipment, duration, 0, early_return_probability=0),
            actual,
        )
        for i, (minute, equipment, duration, actual) in enumerate(jobs, 1)
    ]
    day = LiveDay(
        Lab.from_counts(counts or {"Scope": 1}, horizon),
        0,
        171,
        policy,
        replace(DEFAULT_GA, threshold=threshold),
        trace,
    )
    day.advance(horizon)
    return day


class FairnessTests(unittest.TestCase):
    def test_threshold_and_normalization(self):
        jobs = [(0, "Scope", 10, 10), (0, "Scope", 20, 20), (0, "Scope", 101, 101)]
        day = simulate(jobs, "GA-Fair", 100, 10)
        # Starts at 0 and 10. The third job waits 100 and cannot start.
        cost = 0.45 * 110 / 300 + 0.35 / 3 + 0.2 / 3
        self.assertAlmostEqual(day.decisions[0]["final_fitness"], -cost)
        self.assertAlmostEqual(day.metrics()["excessive_wait_rate"], 1 / 3)
        self.assertEqual(day.metrics()["mean_excess_wait"], 30)
        with self.assertRaises(ValueError):
            simulate(jobs, "GA-Fair", 100, 100)

    def test_fcfs_convoy_and_low_demand(self):
        batch = [(0, "Scope", d, d) for d in (60, 10, 10)]
        self.assertEqual(simulate(batch, "FCFS").waiting_minutes(), 130)
        self.assertEqual(simulate(batch, "SPT").waiting_minutes(), 30)
        idle = [(60 * i, "Scope", 10, 10) for i in range(3)]
        for p in POLICIES:
            day = simulate(idle, p)
            self.assertEqual(day.waiting_minutes(), 0)
            self.assertEqual(day.metrics()["unique_candidates"], 0)

    def test_aging_breaks_repeated_postponement(self):
        jobs = [(0, "Scope", 30, 30), (1, "Scope", 30, 30)]
        jobs.extend((minute, "Scope", 15, 15) for minute in (30, 45, 60, 75, 90, 105))
        spt = simulate(jobs, "SPT")
        aging = simulate(jobs, "Aging-SPT")
        self.assertEqual(spt.starts[2], 120)
        # At 60 age is 59, so 30/(1+59/60)>15. At 75 the order reverses.
        self.assertEqual(aging.starts[2], 75)

    def test_compromise_costs_waiting_minutes(self):
        jobs = [
            (0, "Scope", 61, 61),
            (1, "Scope", 30, 30),
            (61, "Scope", 5, 5),
            (61, "Scope", 25, 25),
        ]
        fair = simulate(jobs, "GA-Fair")
        shortest = simulate(jobs, "SPT")
        fcfs = simulate(jobs, "FCFS")
        self.assertEqual(list(fair.starts), [1, 3, 2, 4])
        self.assertEqual(list(shortest.starts), [1, 3, 4, 2])
        self.assertGreater(fair.waiting_minutes(), shortest.waiting_minutes())
        self.assertLess(fair.waiting_minutes(), fcfs.waiting_minutes())
        self.assertLess(
            fair.metrics()["max_wait_minutes"], shortest.metrics()["max_wait_minutes"]
        )

    def test_permutations_compatibility_and_replay(self):
        rng = np.random.default_rng(171)
        for parent in permutations(range(4)):
            child = swap_mutation(
                order_crossover(parent, tuple(reversed(parent)), rng), rng
            )
            self.assertEqual(sorted(child), list(range(4)))
        jobs = [(0, "Scope", d, d) for d in (45, 90, 91)] + [(0, "Printer", 10, 10)]
        day = simulate(jobs, "GA-Fair", counts={"Scope": 1, "Printer": 1})
        record = snapshot(day, "test", 4)
        self.assertEqual(replay(record, "GA-Fair").events, day.events)
        _, rows = tables(record, day.policy, day.events)
        self.assertEqual(
            [r["duration_group"] for r in rows], ["medium", "medium", "long", "short"]
        )
        released = {}
        for event in day.events:
            m = event["machine"]
            if event["event"] == "started":
                self.assertTrue(m.startswith(day.requests[event["request"]].equipment))
                self.assertGreaterEqual(event["time"], released.get(m, 0))
                released[m] = event["time"] + day.actual[event["request"]]

    def test_hidden_truth_and_budget(self):
        lab = Lab.from_counts({"Scope": 2}, 100)
        r = QueueRequest(1, 0, "Scope", 30, 1, early_return_probability=0)
        orders = []
        for actual in (35, 42):
            trace = [(r, actual)]
            if actual == 42:
                trace.append(
                    (QueueRequest(9, 90, "Scope", 5, 0, early_return_probability=0), 5)
                )
            for p in ("GA-Fair", "Random"):
                day = LiveDay(lab, 0, policy=p, trace=trace)
                day.advance(32)
                for i, d in enumerate((10, 12, 14), 2):
                    day.add(
                        QueueRequest(i, 32, "Scope", d, 0, early_return_probability=0),
                        d,
                    )
                orders.append(day.preview())
                stats = day.decisions[-1]
                self.assertEqual(
                    stats["evaluations"], 6
                )  # Three waiting requests give 3! orders.
                self.assertEqual(stats["evaluations"], stats["matched_budget"])
                if p == "GA-Fair":
                    budget = stats["evaluations"]
                else:
                    self.assertEqual(stats["evaluations"], budget)
        self.assertEqual(orders[:2], orders[2:])

    def test_duration_groups_and_empty_day_exports(self):
        import csv
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch

        from modules.experiments.comparison import compare_records

        jobs = [(0, "Scope", 10, 10), (0, "Scope", 100, 110)]
        day = simulate(jobs, "FCFS", 100, 20)
        records = [
            snapshot(day, "one", 2),
            snapshot(simulate([], "FCFS", 100, 20), "two", 0),
        ]
        with (
            TemporaryDirectory() as temp,
            patch("modules.experiments.result_graphs.save_result_graphs"),
        ):
            path = compare_records(records, Path(temp), ["FCFS", "GA-Fair"])

            def read(name):
                with (path / name).open(encoding="utf-8-sig", newline="") as stream:
                    return list(csv.DictReader(stream))

            groups = {
                r["band"]: r
                for r in read("duration_groups.csv")
                if r["session_id"] == "one" and r["policy"] == "FCFS"
            }
            self.assertEqual(groups["medium"]["mean_wait_minutes"], "")
            self.assertEqual(float(groups["long"]["mean_wait_minutes"]), 100)
            self.assertEqual(float(groups["long"]["never_started_rate"]), 1)
            self.assertEqual(float(groups["short"]["completion_rate"]), 1)
            metrics = read("policy_metrics.csv")
            self.assertEqual(float(metrics[0]["long_short_wait_gap"]), 100)
            self.assertEqual(float(metrics[0]["utilization"]), 0.1)
            intervals = read("wait_intervals.csv")
            self.assertEqual(
                {r["metric"] for r in intervals},
                {"mean_wait_minutes", "excessive_wait_rate"},
            )
            self.assertTrue(
                all(r["days"] == "1" and r["lower"] == "" for r in intervals)
            )

    def test_fcfs_can_beat_search_on_a_realized_day(self):
        # The ten-minute estimate actually takes fourteen. Starting it first
        # leaves seven minutes, too little to admit the eleven-minute job.
        trace = [
            (QueueRequest(1, 0, "Scope", 11, 0, early_return_probability=0), 11),
            (QueueRequest(2, 0, "Scope", 10, 0.01, early_return_probability=0), 14),
        ]
        config = replace(DEFAULT_GA, threshold=12)
        lab = Lab.from_counts({"Scope": 1}, 21)
        fcfs = LiveDay(lab, 0, 171, "FCFS", config, trace)
        fair = LiveDay(lab, 0, 171, "GA-Fair", config, trace)
        for day in (fcfs, fair):
            day.advance(21)
        self.assertEqual(fcfs.metrics()["completed"], fair.metrics()["completed"])
        self.assertEqual(fcfs.waiting_minutes(), 11)
        self.assertEqual(fair.waiting_minutes(), 21)
        self.assertEqual(fcfs.metrics()["excessive_wait_rate"], 0)
        self.assertEqual(fair.metrics()["excessive_wait_rate"], 0.5)
