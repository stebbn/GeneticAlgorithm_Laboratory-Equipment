from collections import defaultdict
from time import perf_counter

import numpy as np

from modules.config import DEFAULT_GA

from .metrics import calculate_metrics
from .monte_carlo import durations
from .preparation import Preparation
from .projection import POLICIES, plan_groups


class LiveDay:
    def __init__(
        self,
        lab,
        opening,
        seed=171,
        policy="GA-Fair",
        config=DEFAULT_GA,
        trace=(),
        *,
        preparation=None,
        diagnostics=None,
    ):
        if (
            not lab.machines
            or lab.minutes < 1
            or opening < 0
            or opening + lab.minutes > 1440
        ):
            raise ValueError("Choose machines and valid same-day operating hours")
        if policy not in POLICIES or seed < 0:
            raise ValueError("Invalid policy or seed")
        config.prolonged_threshold(lab.minutes)
        self.preparation = preparation or {}
        self.diagnostics = diagnostics
        self.states = {m.id: "default" for m in lab.machines}
        self.resets = {}
        self.preparing = {}
        self.setup_minutes = {}
        self.reset_minutes = {}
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
            or r.equipment not in {m.equipment for m in self.lab.machines}
        ):
            raise ValueError("Check request ID, arrival, equipment, and duration")
        if actual is None:
            rng = np.random.default_rng([self.seed, 1, r.id])
            actual = int(durations(r, rng, 1)[0])
        if actual < 1:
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
            }
            self._preview = plan_groups(
                self.policy,
                self.waiting.values(),
                self.lab.machines,
                self.running,
                self.resets,
                self.states,
                self.preparation,
                self.now,
                self.closing,
                self.lab.minutes,
                self.seed,
                self.config,
                stats,
                self.diagnostics,
            )
            stats["seconds"] = perf_counter() - start
            self.runtime += stats["seconds"]
            self.decisions.append(stats)
        return self._preview

    def dispatch(self):
        if self.dispatch_minute != self.now:
            self.phase = 0
        self.dispatch_minute = self.now
        self.phase += 1
        for slot in self.preview():
            if slot.start == self.now and slot.machine.id not in self.running:
                r, machine = slot.request, slot.machine.id
                self.waiting.pop(r.id)
                start = self.now + slot.preparation
                self.running[machine] = (r, start)
                self._ends[machine] = start + self.actual[r.id]
                self.setup_minutes[r.id] = slot.preparation
                if slot.preparation:
                    self.preparing[machine] = start
                    self.record("preparing", r, machine)
                else:
                    self.starts[r.id] = start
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
            for machine in sorted(self.resets):
                if self.resets[machine] == event:
                    del self.resets[machine]
                    self.states[machine] = "default"
            for machine in sorted(self.preparing):
                if self.preparing[machine] == event:
                    del self.preparing[machine]
                    job, _ = self.running[machine]
                    self.starts[job.id] = event
                    self.record("started", job, machine)
            for machine in sorted(self.running):
                if self._ends[machine] == event:
                    r, _ = self.running.pop(machine)
                    del self._ends[machine]
                    self.outcomes[r.id] = "completed"
                    self.record("completed", r, machine)
                    rule = self.preparation.get(r.equipment, Preparation())
                    self.states[machine] = rule.after(r.configuration)
                    if rule.reset and event < self.closing:
                        self.resets[machine] = min(self.closing, event + rule.reset)
                        self.reset_minutes[r.id] = self.resets[machine] - event
                        self.record("reset", r, machine)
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
        return min(
            [
                self.closing,
                *self._future,
                *self._ends.values(),
                *self.preparing.values(),
                *self.resets.values(),
            ]
        )

    def waiting_minutes(self):
        return sum(
            self.starts.get(i, self.now) - r.arrival for i, r in self.requests.items()
        )

    def metrics(self):
        return calculate_metrics(self)
