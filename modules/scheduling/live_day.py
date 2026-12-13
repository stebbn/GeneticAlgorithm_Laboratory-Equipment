from collections import defaultdict
from time import perf_counter

import numpy as np

from modules.config import QUICK_GA

from .metrics import calculate_metrics
from .scheduler import (
    QUEUE_POLICIES,
    decode_live,
    durations,
    estimated_availability,
    plan,
)


class LiveDay:
    def __init__(
        self,
        lab,
        opening,
        seed=171,
        policy="GA",
        config=QUICK_GA,
        trace=(),
        *,
        queue=False,
    ):
        if (
            not lab.machines
            or lab.minutes < 1
            or opening < 0
            or opening + lab.minutes > 1440
        ):
            raise ValueError("Choose machines and valid same-day operating hours")
        if (
            policy not in ((*QUEUE_POLICIES, "GA") if queue else ("GA", "FCFS", "EDF"))
            or seed < 0
        ):
            raise ValueError("Invalid policy or seed")
        if not (
            1 <= config.elite_count <= config.population_size
            and 1 <= config.tournament_size <= config.population_size
            and config.generations >= 0
            and config.monte_carlo_runs >= 1
            and 0 <= config.mutation_rate <= 1
            and 0 <= config.crossover_rate <= 1
        ):
            raise ValueError("Invalid GA configuration")
        if queue:
            config.prolonged_threshold(lab.minutes)
        self.queue = queue
        self.decisions = []
        self.phases = {}
        self.dispatch_minute = None
        self.phase = 0
        self.lab, self.now, self.closing = lab, opening, opening + lab.minutes
        self.policy, self.seed, self.config = policy, seed, config
        self.waiting, self.running, self.requests = {}, {}, {}
        self.events, self.outcomes, self.starts = [], {}, {}
        self.actual, self._ends = {}, {}
        self._future = defaultdict(list)
        self._preview = None
        self.runtime = 0.0
        seen = set()

        for request, actual in trace:
            if request.id in seen or not opening <= request.arrival < self.closing:
                raise ValueError("Duplicate request or arrival outside operating hours")
            seen.add(request.id)
            self._future[request.arrival].append((request, actual))
        self._receive()

    def record(self, kind, request, machine=""):
        self.events.append(
            {"time": self.now, "event": kind, "request": request.id, "machine": machine}
        )

    def _receive(self):
        for request, actual in self._future.pop(self.now, []):
            self.add(request, actual)

    def add(self, r, actual=None):
        if (
            self.now >= self.closing
            or r.arrival != self.now
            or r.id in self.requests
            or r.id < 1
            or r.duration <= 0
            or (not self.queue and not self.now <= r.deadline <= self.closing)
            or (not self.queue and not 1 <= r.urgency <= 5)
            or not 0
            <= getattr(r, "overrun_min", 0.10)
            <= getattr(r, "overrun_max", 0.40)
            or not 0 <= r.overrun_probability <= 1
            or r.equipment not in {m.equipment for m in self.lab.machines}
        ):
            raise ValueError(
                "Check request ID, arrival, equipment, duration, deadline and urgency"
            )
        if actual is None:
            rng = np.random.default_rng([self.seed, 1, r.id])
            actual = int(durations(r, rng, 1)[0])
        if actual < 1 or (not self.queue and actual < r.duration):
            raise ValueError("Invalid realized service duration")

        self.actual[r.id] = actual
        self.requests[r.id] = self.waiting[r.id] = r
        self.phases[r.id] = self.phase if self.dispatch_minute == self.now else 0
        self.record("arrived", r)
        self._preview = None

    def preview(self):
        if self._preview is None:
            start = perf_counter()
            stats = {
                "minute": self.now,
                "waiting": len(self.waiting),
                "evaluations": 0,
                "matched_budget": 0,
                "improved": 0,
                "calibration_seconds": 0.0,
            }
            self._preview = plan(
                self.policy,
                self.waiting.values(),
                self.lab.machines,
                self.running,
                self.now,
                self.closing,
                self.seed,
                self.config,
                self.queue,
                stats,
                self.lab.minutes,
            )
            stats["seconds"] = perf_counter() - start - stats["calibration_seconds"]
            self.runtime += stats["seconds"]
            if self.queue:
                self.decisions.append(stats)
        return self._preview

    def displayed_plan(self):
        order = [slot.request for slot in self.preview()]
        ready = estimated_availability(self.lab.machines, self.running, self.now)

        return decode_live(order, self.lab.machines, ready, self.closing)

    def dispatch(self):
        if self.dispatch_minute != self.now:
            self.phase = 0
        self.dispatch_minute = self.now
        self.phase += 1
        for slot in self.preview():
            if slot.start == self.now and slot.machine.id not in self.running:
                r, machine = slot.request, slot.machine.id
                self.waiting.pop(r.id)
                self.starts[r.id] = self.now
                self.running[machine] = (r, self.now)
                self._ends[machine] = self.now + self.actual[r.id]
                self.record("started", r, machine)

        self._preview = [
            slot for slot in self._preview if slot.request.id in self.waiting
        ]

    def advance(self, target=None):
        if self.now == self.closing:
            return
        if target is not None and not self.now <= target <= self.closing:
            raise ValueError("Target outside remaining lab day")

        self.dispatch()

        while True:
            event = self.next_event()
            if target is not None and target < event:
                self.now = target
                return
            self.now = event
            for machine in sorted(self.running):
                if self._ends[machine] == event:
                    r, _ = self.running.pop(machine)
                    del self._ends[machine]
                    self.outcomes[r.id] = "completed"
                    self.record("completed", r, machine)
            self._receive()
            self._preview = None

            if event == self.closing:
                for machine, (r, _) in self.running.items():
                    self.outcomes[r.id] = "unfinished"
                    self.record("unfinished", r, machine)

                for r in self.waiting.values():
                    self.outcomes[r.id] = "never_started"
                    self.record("never_started", r)

                self.waiting.clear()
                self.running.clear()
                self._preview = []
                return
            if target is None or self.now == target:
                return

            self.dispatch()

    def next_event(self):
        return min([self.closing, *self._future, *self._ends.values()])

    def waiting_minutes(self):
        return sum(
            self.starts.get(i, self.now) - r.arrival for i, r in self.requests.items()
        )

    def metrics(self):
        return calculate_metrics(self)
