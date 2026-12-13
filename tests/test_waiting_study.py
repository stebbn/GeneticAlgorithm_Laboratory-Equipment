import unittest

from modules.experiments.sessions import replay, snapshot
from modules.experiments.workloads import workload
from modules.scheduling.live_day import LiveDay
from modules.scheduling.models import Lab, QueueRequest
from modules.scheduling.projection import POLICIES


class WaitingStudyTests(unittest.TestCase):
    def test_all_arrival_wait_and_completion_at_closing(self):
        day = LiveDay(Lab.from_counts({"Scope": 1}, 60), 0, policy="SPT")

        for uid, duration in enumerate((60, 60), 1):
            day.add(QueueRequest(uid, 0, "Scope", duration, 0), duration)

        day.advance(60)

        self.assertEqual(day.starts, {1: 0})
        self.assertEqual(day.metrics()["mean_wait_minutes"], 30)
        self.assertEqual(day.metrics()["never_started"], 1)
        self.assertEqual(day.metrics()["completed"], 1)

    def test_shortest_first_and_overrun(self):
        day = LiveDay(Lab.from_counts({"Scope": 1}, 20), 0, policy="SPT")
        day.add(QueueRequest(1, 0, "Scope", 15, 0), 16)
        day.add(QueueRequest(2, 0, "Scope", 5, 0), 5)

        day.advance(20)

        self.assertEqual(day.starts, {2: 0, 1: 5})
        self.assertEqual(day.metrics()["unfinished"], 1)

    def test_empty_day_and_small_search_budget(self):
        lab = Lab.from_counts({"Scope": 1}, 60)
        empty = LiveDay(lab, 0)

        empty.advance(60)
        self.assertIsNone(empty.metrics()["mean_wait_minutes"])

        for n in (1, 2, 9):
            counts = []
            for policy in ("GA-Fair", "Random"):
                day = LiveDay(lab, 0, policy=policy)
                for uid in range(1, n + 1):
                    day.add(QueueRequest(uid, 0, "Scope", 11 - uid, 0), 11 - uid)
                day.dispatch()
                counts.append(day.decisions[0]["evaluations"])
            self.assertEqual(*counts)
            if n <= 2:
                self.assertEqual(counts[0], 0 if n == 1 else 2)

    def test_shared_clock_manual_arrival_and_replay(self):
        counts = {"Scope": 1, "Printer": 1}
        trace = workload(30, 0, 240, counts, 171)

        for event_steps in (True, False):
            days = [
                LiveDay(Lab.from_counts(counts, 240), 0, 171, p, trace=trace)
                for p in POLICIES
            ]

            for day in days:
                day.add(QueueRequest(31, 0, "Scope", 24, 0))
                day.dispatch()
                day.add(QueueRequest(32, 0, "Scope", 12, 0))

            while days[0].now < 240:
                for day in days:
                    day.dispatch()
                target = (
                    min(day.next_event() for day in days)
                    if event_steps
                    else days[0].now + 1
                )
                for day in days:
                    day.advance(target)
                    day.preview()

            record = snapshot(days[2], "test", 30)

            for day in days:
                self.assertEqual(day.events, replay(record, day.policy).events)

    def test_release_and_arrival_share_timestamp(self):
        day = LiveDay(
            Lab.from_counts({"Scope": 1, "Printer": 1}, 60), 900, policy="SPT"
        )
        for uid, minute, duration, equipment in [
            (1, 900, 10, "Scope"),
            (2, 900, 20, "Scope"),
        ]:
            day.add(QueueRequest(uid, minute, equipment, duration), duration)
        day.advance(910)
        day.add(QueueRequest(3, 910, "Scope", 5), 5)
        day.add(QueueRequest(4, 910, "Printer", 5), 5)
        day.dispatch()
        self.assertEqual(day.starts, {1: 900, 3: 910, 4: 910})
