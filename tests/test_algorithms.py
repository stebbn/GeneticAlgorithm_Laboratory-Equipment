import unittest

from modules.algorithms.heuristics import priority_orders
from modules.scheduling.models import QueueRequest
from modules.scheduling.preparation import Preparation


class QueueOrderTests(unittest.TestCase):
    def test_priority_and_ties(self):
        waiting = [
            QueueRequest(3, 90, "Scope", 20, 0),
            QueueRequest(1, 0, "Scope", 40, 0),
            QueueRequest(2, 90, "Scope", 20, 0),
        ]
        expected = {"FCFS": [1, 2, 3], "SPT": [2, 3, 1], "Aging-SPT": [1, 2, 3]}
        orders = priority_orders(waiting, Preparation(), "default", 90, 60)
        for policy, ids in expected.items():
            with self.subTest(policy=policy):
                self.assertEqual(orders[policy], tuple(ids))
