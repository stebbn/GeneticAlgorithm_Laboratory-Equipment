import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from modules.experiments.research import compare_records, replay, snapshot, tables
from modules.scheduling.live_day import LiveDay
from modules.scheduling.models import Lab
from modules.scheduling.rolling import Arrival


class ResearchTests(unittest.TestCase):
    def test_partial_and_closed_request_times(self):
        day = LiveDay(Lab.from_counts({"Scope": 1}, 60), 600)
        day.add(Arrival(1, 600, "Scope", 27, 660, 1, 0), 27)
        day.advance(612)
        day.add(Arrival(2, 612, "Scope", 20, 660, 1, 0), 20)
        partial = snapshot(day, "sample", 1)
        with self.assertRaises(ValueError):
            replay(partial, "GA")
        row = tables(partial, "GA", partial["events"])[1][-1]
        self.assertEqual(
            (row["requested_at"], row["actual_start"], row["wait_minutes"]),
            ("10:12", "", None),
        )
        day.advance(650)
        day.add(Arrival(3, 650, "Scope", 10, 660, 1, 1), 13)
        day.dispatch()
        day.add(Arrival(4, 650, "Scope", 12, 660, 1, 0), 12)
        day.advance(660)
        record = snapshot(day, "sample", 1)
        self.assertEqual(replay(record, "GA").events, day.events)
        requests, rows = tables(record, "GA", day.events)
        self.assertEqual(
            [r["source"] for r in requests], ["random", "manual", "manual", "manual"]
        )
        self.assertEqual(
            (
                rows[1]["actual_start"],
                rows[1]["actual_finish"],
                rows[1]["wait_minutes"],
            ),
            ("10:27", "10:47", 15),
        )
        self.assertEqual(
            (rows[2]["status"], rows[2]["actual_finish"]), ("unfinished", "")
        )
        self.assertEqual(
            (rows[3]["status"], rows[3]["wait_minutes"]), ("never_started", None)
        )
        with TemporaryDirectory() as tmp:
            path = compare_records([record], Path(tmp))

            def read(name):
                with (path / name).open(encoding="utf-8-sig", newline="") as stream:
                    return list(csv.DictReader(stream))

            service = read("service_outcomes.csv")
            for metrics in read("policy_metrics.csv"):
                outcomes = [r for r in service if r["policy"] == metrics["policy"]]
                self.assertEqual(len(outcomes), len(requests))
                self.assertEqual(
                    sum(r["on_time"] == "True" for r in outcomes),
                    int(metrics["on_time"]),
                )
                self.assertEqual(
                    sum(r["status"] == "completed" for r in outcomes),
                    int(metrics["completed"]),
                )
