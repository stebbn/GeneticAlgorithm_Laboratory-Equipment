import unittest
from dataclasses import replace

from modules.config import DEFAULT_GA
from modules.experiments.sessions import replay, snapshot
from modules.scheduling.live_day import LiveDay
from modules.scheduling.models import Lab, QueueRequest
from modules.scheduling.preparation import Preparation
from modules.scheduling.projection import POLICIES, Group


def job(uid, mode="UV", duration=20):
    return QueueRequest(uid, 0, "Instrument", duration, configuration=mode)


def simulate(rule, policy="FCFS", actual=15):
    lab = Lab.from_counts({"Instrument": 1}, 100)
    trace = [(job(1), actual), (job(2), 25), (job(3, "Visible"), 20)]
    day = LiveDay(lab, 0, policy=policy, trace=trace, preparation={"Instrument": rule})
    day.advance(100)
    return day


class PreparationTests(unittest.TestCase):
    def test_fixed_persistent_reset_and_replay(self):
        for rule, starts, setup, reset in (
            (Preparation("fixed", 2), [2, 19, 46], 6, 0),
            (Preparation("persistent", 2, 2), [4, 21, 50], 10, 0),
            (Preparation("reset", 2, 2, 1), [4, 24, 54], 12, 3),
        ):
            day = simulate(rule)
            self.assertEqual(list(day.starts.values()), starts)
            metrics = day.metrics()
            self.assertEqual(metrics["preparation_minutes"], setup)
            self.assertEqual(metrics["reset_minutes"], reset)
            self.assertEqual(metrics["utilization"], (setup + reset + 60) / 100)
            self.assertEqual(metrics["mean_wait_minutes"], sum(starts) / 3)
            self.assertEqual(metrics["completed"], 3)
            self.assertEqual(replay(snapshot(day, "x", 3), "FCFS").events, day.events)

    def test_budget_and_search(self):
        for policy in ("Random", "GA-Fair"):
            day = simulate(Preparation("persistent", 2, 2), policy)
            self.assertEqual(day.decisions[0]["evaluations"], 6)
            self.assertEqual(day.decisions[0]["matched_budget"], 6)

    def test_fixed_immediate_assignment(self):
        group = Group(
            {i: job(i) for i in range(1, 5)},
            Preparation("fixed", 2),
            0,
            100,
            100,
            4,
            2,
            DEFAULT_GA,
        )
        for durations in ({1: 10, 2: 25, 3: 17, 4: 20}, {1: 30, 2: 15, 3: 18, 4: 17}):
            slots = group.schedule(
                [1, 2, 3, 4], [(0, "a", "default"), (0, "b", "default")], durations
            )
            self.assertEqual(
                [s[:4] for s in slots[:2]], [(1, "a", 0, 2), (2, "b", 0, 2)]
            )
            self.assertEqual(slots[2][2], 2 + min(durations[1], durations[2]))

    def test_fit_and_information(self):
        for policy in POLICIES:
            day = LiveDay(
                Lab.from_counts({"Instrument": 1}, 22),
                0,
                policy=policy,
                preparation={"Instrument": Preparation("fixed", 3)},
            )
            day.add(job(1), 10)
            day.add(job(2, duration=19), 21)
            day.advance(22)
            self.assertEqual(day.starts, {2: 3})
            self.assertEqual(day.outcomes, {1: "never_started", 2: "unfinished"})
            self.assertEqual(day.metrics()["utilization"], 1)

    def test_parallel_groups_and_same_minute_dispatch(self):
        machines = {"Instrument": 2, "Other": 1}
        day = LiveDay(
            Lab.from_counts(machines, 100),
            0,
            policy="GA-Fair",
            preparation={"Instrument": Preparation(minutes=2)},
        )
        for uid in range(1, 6):
            item = job(uid)
            day.add(item if uid <= 3 else replace(item, equipment="Other"), 20)
        day.dispatch()
        self.assertEqual(day.decisions[0]["evaluations"], 6 + 2)
        self.assertEqual(len(day.running), 3)
        day.advance(100)
        self.assertEqual(day.metrics()["completed"], 5)
        self.assertEqual(day.metrics()["preparation_minutes"], 6)

    def test_no_leak_from_ongoing_service(self):
        for policy in ("GA-Fair", "Random"):
            plans = []
            for actual in (25, 28):
                day = LiveDay(
                    Lab.from_counts({"Instrument": 2}, 100),
                    0,
                    policy=policy,
                    preparation={"Instrument": Preparation("persistent", 2, 2)},
                )
                day.add(job(1), actual)
                day.advance(25)
                for uid in (2, 3, 4):
                    day.add(replace(job(uid, duration=uid * 5), arrival=25), uid * 5)
                plans.append((day.preview(), day.decisions[-1]["final_fitness"]))
            self.assertEqual(*plans)

    def test_group_denominators(self):
        config = replace(
            DEFAULT_GA,
            threshold=40,
            wait_weight=0.405,
            starvation_weight=0.315,
            incomplete_weight=0.18,
            preparation_weight=0.10,
        )
        group = Group({1: job(1)}, Preparation("fixed", 2), 0, 100, 100, 3, 2, config)
        score = group.objective([([(0, "a", "default")], {1: 20})])
        self.assertAlmostEqual(score((1,)), 0.405 * 2 / 300 + 0.1 * 2 / 200)
