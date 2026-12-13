import unittest

from modules.scheduling.live_day import LiveDay
from modules.scheduling.models import Lab
from modules.scheduling.rolling import Arrival, decode_live


def request(i, time, duration, deadline=1020, equipment="Scope", risk=0):
    return Arrival(i, time, equipment, duration, deadline, 3, risk)


class RollingTests(unittest.TestCase):
    def test_microscope_example(self):
        lab = Lab.from_counts({"Scope": 1}, 120)
        first = request(1, 900, 80)
        earlier = request(2, 950, 30)
        newcomer = request(3, 960, 10, 995)
        slots = decode_live([newcomer, earlier], lab.machines, {"Scope-01": 980}, 1020)
        self.assertEqual([(s.start, s.end) for s in slots], [(980, 990), (990, 1020)])

        for policy, expected in (("GA", 3), ("FCFS", 2), ("EDF", 3)):
            day = LiveDay(
                lab,
                900,
                policy=policy,
                trace=[(r, r.duration) for r in (first, earlier, newcomer)],
            )
            day.advance(1020)
            self.assertEqual(day.metrics()["on_time"], expected)
            self.assertEqual(day.metrics()["completed"], 3)

    def test_release_and_arrival_share_timestamp(self):
        day = LiveDay(
            Lab.from_counts({"Scope": 1, "Printer": 1}, 60), 900, policy="EDF"
        )
        day.add(request(1, 900, 10, 960), 10)
        day.add(request(2, 900, 10, 960), 10)

        day.advance(910)
        day.add(request(3, 910, 5, 915), 5)
        day.add(request(4, 910, 5, 915, "Printer"), 5)
        day.dispatch()

        self.assertEqual(day.running["Scope-01"][0].id, 3)
        self.assertEqual(day.running["Printer-01"][0].id, 4)
        self.assertEqual(day.starts[1], 900)

    def test_hidden_service_and_future_arrivals(self):
        first = request(1, 900, 30, 960, risk=1)
        batch = [
            (first, 36),
            (request(2, 910, 5, 960), 5),
            (request(3, 910, 8, 960), 8),
        ]
        lab = Lab.from_counts({"Scope": 1}, 60)
        traces = [batch, [(first, 40), *batch[1:], (request(4, 945, 5, 960), 5)], batch]
        days = [LiveDay(lab, 900, trace=t) for t in traces]

        for day in days:
            day.advance(910)
            day.advance(932)
            day.add(request(5, 932, 5, 960), 5)
            self.assertIn("Scope-01", day.running)

        self.assertEqual(days[0].preview(), days[1].preview())
        self.assertTrue(all(s.start > 932 for s in days[0].preview()))

        for day in days:
            day.advance(935)
        self.assertEqual(days[0].events, days[1].events)
        for day in days:
            day.advance(960)

        self.assertEqual(days[0].events, days[2].events)

    def test_closing_partition_and_empty_denominators(self):
        day = LiveDay(Lab.from_counts({"Scope": 1, "Printer": 1}, 20), 900)
        self.assertIsNone(day.metrics()["mean_wait_minutes"])

        for r, actual in [
            (request(1, 900, 20, 920), 20),
            (request(2, 900, 19, 920, "Printer", 1), 23),
            (request(3, 900, 30, 920), 30),
        ]:
            day.add(r, actual)

        day.advance(920)
        self.assertEqual(
            day.outcomes, {1: "completed", 2: "unfinished", 3: "never_started"}
        )

        self.assertEqual(day.metrics()["starters"], 2)
        self.assertEqual(day.metrics()["on_time_fraction"], 1 / 3)

        with self.assertRaises(ValueError):
            day.add(request(4, 920, 1, 920))
