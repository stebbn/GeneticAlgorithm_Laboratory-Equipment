import unittest

from modules.scheduling.models import Lab, Machine, Request
from modules.scheduling.scheduler import decode, fcfs_order


class SchedulerTests(unittest.TestCase):
    def test_compatibility_tie_break_closing_and_skip(self):
        lab = Lab(
            (
                Machine("P2", "Printer"),
                Machine("P1", "Printer"),
                Machine("M1", "Microscope"),
            ),
            minutes=100,
        )
        requests = (
            Request(10, 1, "Printer", 60, 100, 1, 1, 1),
            Request(20, 2, "Printer", 60, 100, 1, 1, 1),
            Request(30, 3, "Printer", 30, 100, 1, 1, 1),
            Request(40, 4, "Printer", 20, 100, 1, 1, 1),
            Request(50, 5, "Microscope", 80, 100, 1, 1, 1),
            Request(60, 6, "Unknown", 10, 100, 1, 1, 1),
        )
        order = fcfs_order(requests[::-1])
        schedule = decode(order, requests, lab, buffered=True)
        self.assertEqual([r.id for r in schedule.unscheduled], [30, 60])
        self.assertEqual(
            [
                (r.request.id, r.machine.id, r.start, r.end, r.buffer)
                for r in schedule.reservations
            ],
            [
                (10, "P1", 0, 60, 15),
                (20, "P2", 0, 60, 15),
                (40, "P1", 75, 95, 5),
                (50, "M1", 0, 80, 20),
            ],
        )
        available = {}
        for booking in schedule.reservations:
            self.assertEqual(booking.request.equipment, booking.machine.equipment)
            self.assertGreaterEqual(booking.start, available.get(booking.machine.id, 0))
            available[booking.machine.id] = booking.end + booking.buffer
            self.assertLessEqual(available[booking.machine.id], lab.minutes)
        standard = decode(order, requests, lab, buffered=False)
        self.assertEqual([r.id for r in standard.unscheduled], [60])
        self.assertTrue(all(r.buffer == 0 for r in standard.reservations))

    def test_reject_duplicate_or_missing_genes(self):
        requests = (Request(1, 1, "P", 10, 100, 1, 1, 0),)
        for order in ((), (1, 1), (2,)):
            with self.subTest(order=order), self.assertRaises(ValueError):
                decode(order, requests, Lab.from_counts({"P": 1}), buffered=False)
