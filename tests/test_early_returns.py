import unittest
from dataclasses import replace

import numpy as np

from modules.config import QUICK_GA
from modules.experiments.sessions import replay, snapshot, tables
from modules.experiments.workloads import PROFILES, workload
from modules.scheduling.live_day import LiveDay
from modules.scheduling.models import Lab, QueueRequest
from modules.scheduling.monte_carlo import durations, expected_total
from modules.scheduling.scheduler import QUEUE_POLICIES


def request(uid, estimate, early=0.2, late=0.3):
    return QueueRequest(uid, 0, "Scope", estimate, late, early_return_probability=early)


class EarlyReturnTests(unittest.TestCase):
    def test_distribution_and_validation(self):
        default = QueueRequest(1, 0, "Scope", 60)
        self.assertEqual(
            (default.early_return_probability, default.overrun_probability), (0.2, 0.3)
        )
        for early, late in [(-0.1, 0.3), (0.6, 0.5), (0.5, -0.1)]:
            with self.assertRaises(ValueError):
                request(1, 60, early, late)
        for changes in (
            dict(early_max=1.1),
            dict(overrun_min=0.6),
            dict(early_min=-0.1),
        ):
            with self.assertRaises(ValueError):
                replace(request(1, 60), **changes)
        rng = np.random.default_rng(171)
        values = durations(request(1, 60), rng, 20000)
        for mask, rate in ((values < 60, 0.2), (values == 60, 0.5), (values > 60, 0.3)):
            self.assertAlmostEqual(mask.mean(), rate, delta=0.015)
        self.assertTrue(np.all((values >= 36) & (values <= 84)))
        self.assertTrue(np.all(durations(request(1, 1, 1, 0), rng, 30) == 1))
        self.assertTrue(np.all(durations(request(1, 60, 0, 0), rng, 30) == 60))
        self.assertTrue(np.all(durations(request(1, 60, 0, 1), rng, 30) > 60))

    def test_conditional_remaining_time(self):
        rng = np.random.default_rng(123)
        job = request(1, 60)
        for elapsed in (0, 41, 54, 60, 65, 80):
            samples = durations(job, rng, 30000, elapsed)
            self.assertTrue(np.all(samples > elapsed))
            self.assertAlmostEqual(
                samples.mean(), expected_total(job, elapsed), delta=0.25
            )
            if elapsed >= 54:
                self.assertTrue(np.all(samples >= 60))

    def test_release_and_occupancy(self):
        trace = [(request(1, 90), 60), (request(2, 30), 30)]
        day = LiveDay(
            Lab.from_counts({"Scope": 1}, 120),
            0,
            policy="FCFS",
            trace=trace,
            queue=True,
        )
        day.advance(120)
        self.assertEqual(day.starts, {1: 0, 2: 60})
        self.assertEqual(day.metrics()["utilization"], 0.75)
        self.assertEqual(day.metrics()["observed_saved_minutes"], 30)
        record = snapshot(day, "test", 2)
        rows = tables(record, "FCFS", day.events)[1]
        self.assertEqual(
            (rows[0]["actual_finish"], rows[0]["return_type"]), ("01:00", "Early")
        )
        for policy in QUEUE_POLICIES:
            self.assertEqual(replay(record, policy).actual, day.actual)

    def test_estimate_must_fit_and_partial_service_is_censored(self):
        for policy in QUEUE_POLICIES:
            trace = [(request(1, 90), 60), (request(2, 70), 81)]
            day = LiveDay(
                Lab.from_counts({"Scope": 1}, 75),
                0,
                policy=policy,
                trace=trace,
                queue=True,
            )
            day.advance(75)
            self.assertEqual(day.outcomes, {1: "never_started", 2: "unfinished"})
            self.assertEqual(day.metrics()["generated_early_count"], 1)
            self.assertEqual(day.metrics()["observed_count"], 0)
            self.assertIsNone(day.metrics()["observed_early_rate"])
            self.assertEqual(day.metrics()["utilization"], 1)

    def test_common_random_numbers(self):
        def trace(profile):
            return workload(100, 0, 480, {"Scope": 1}, 171, queue=True, profile=profile)

        for profile in PROFILES:
            self.assertEqual(trace(profile), trace(profile))
        for (old, a), (new, b) in zip(trace("original"), trace("balanced")):
            self.assertEqual(replace(new, early_return_probability=0), old)
            self.assertEqual(a > old.duration, b > new.duration)
            self.assertLessEqual(b, a)

    def test_legacy_session(self):
        day = LiveDay(Lab.from_counts({"Scope": 1}, 120), 0, policy="FCFS", queue=True)
        day.add(request(1, 60, 0, 0.3), 70)
        day.advance(120)
        record = snapshot(day, "old", 1)
        record["ga"].pop("shared_projection")
        for field in ("early_return_probability", "early_min", "early_max"):
            record["arrivals"][0]["request"].pop(field)
        restored = replay(record, "FCFS")
        self.assertEqual(day.events, restored.events)
        self.assertFalse(restored.config.shared_projection)

    def test_fitness_uses_sampled_release_and_ignores_hidden_truth(self):
        config = replace(QUICK_GA, threshold=80)
        first = replace(request(1, 60, 1, 0), early_min=0.25, early_max=0.25)
        for actual in (40, 50):
            day = LiveDay(
                Lab.from_counts({"Scope": 1}, 120),
                0,
                policy="GA-Fair",
                config=config,
                queue=True,
            )
            day.add(first, actual)
            day.add(request(2, 60, 0, 0), 60)
            day.preview()
            self.assertAlmostEqual(day.decisions[0]["final_fitness"], -0.45 * 45 / 240)
            day.dispatch()
            self.assertEqual(day.starts, {1: 0})
