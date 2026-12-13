"""One equipment group. Only public state enters this module."""

from dataclasses import dataclass, replace
from itertools import permutations
from math import factorial

import numpy as np

from modules.algorithms.heuristics import aging_priority, priority_orders
from modules.algorithms.search import optimize
from modules.config import GAConfig

from .models import Slot
from .monte_carlo import durations, expected_total
from .preparation import Preparation

POLICIES = ("FCFS", "SPT", "Aging-SPT", "Setup-Aging", "GA-Fair", "Random")


@dataclass
class Group:
    requests: dict
    rule: Preparation
    now: int
    closing: int
    horizon: int
    total_requests: int
    total_machines: int
    config: GAConfig

    def schedule(self, order, releases, service, dynamic=False):
        """Visit availability events in order. Only a dispatched job reveals its release."""
        pending = list(order)
        machines = list(releases)
        assignments = []
        while pending and machines:
            minute, machine, state = min(machines)
            machines.remove((minute, machine, state))
            if minute >= self.closing:
                break
            chosen = None
            for uid in pending:
                request = self.requests[uid]
                setup = self.rule.time(state, request.configuration)
                if minute + setup + request.duration + self.rule.reset > self.closing:
                    continue
                if not dynamic:
                    chosen = (None, uid, setup)
                    break
                rank = aging_priority(
                    request, setup, minute, self.config.aging_constant
                )
                if chosen is None or rank < chosen[0]:
                    chosen = (rank, uid, setup)
            if chosen is None:
                continue
            _, uid, setup = chosen
            pending.remove(uid)
            request = self.requests[uid]
            start = minute + setup
            end = start + service[uid]
            assignments.append((uid, machine, minute, start, end))
            machines.append(
                (end + self.rule.reset, machine, self.rule.after(request.configuration))
            )
        return assignments

    def objective(self, scenarios, signatures=None):
        config = self.config
        threshold = config.prolonged_threshold(self.horizon)
        scale = max(1, self.horizon - threshold)
        baseline = sum(self.closing - r.arrival for r in self.requests.values())
        penalty = {
            i: max(0, self.closing - r.arrival - threshold) ** 2
            for i, r in self.requests.items()
        }
        base_excess = sum(penalty.values())
        count = len(scenarios) * self.total_requests

        def evaluate(order):
            waiting = excess = incomplete = overhead = 0
            signature = []
            for releases, service in scenarios:
                assignments = self.schedule(order, releases, service)
                if signatures is not None:
                    signature.append(tuple(assignments))
                waiting += baseline
                excess += base_excess
                incomplete += len(order)
                for uid, _, minute, start, end in assignments:
                    waiting -= self.closing - start
                    wait = start - self.requests[uid].arrival
                    excess += max(0, wait - threshold) ** 2 - penalty[uid]
                    incomplete -= int(end <= self.closing)
                    overhead += start - minute
            if signatures is not None:
                signatures.add(tuple(signature))
            return (
                config.wait_weight * waiting / (count * self.horizon)
                + config.starvation_weight * excess / (count * scale**2)
                + config.incomplete_weight * incomplete / count
                + config.preparation_weight
                * overhead
                / (len(scenarios) * self.total_machines * self.horizon)
            )

        return evaluate


def plan_groups(
    policy,
    waiting,
    machines,
    running,
    resets,
    states,
    rules,
    now,
    closing,
    horizon,
    seed,
    config,
    stats,
    diagnostics=None,
):
    slots = []
    for index, kind in enumerate(sorted({m.equipment for m in machines})):
        requests = {r.id: r for r in waiting if r.equipment == kind}
        if not requests:
            continue
        units = {m.id: m for m in machines if m.equipment == kind}
        rule = rules.get(kind, Preparation())
        group = Group(
            requests, rule, now, closing, horizon, len(waiting), len(machines), config
        )
        estimates = {i: r.duration for i, r in requests.items()}
        releases = []
        for machine in units:
            state = states[machine]
            ready = resets.get(machine, now)
            if machine in running:
                job, start = running[machine]
                ready = (
                    start
                    + int(np.ceil(expected_total(job, max(0, now - start))))
                    + rule.reset
                )
                state = rule.after(job.configuration)
            releases.append((ready, machine, state))
        orders = priority_orders(
            requests.values(), rule, min(releases)[2], now, config.aging_constant
        )
        order = orders.get(policy, orders["FCFS"])
        free = [state for ready, _, state in releases if ready == now]
        choices = sum(
            any(
                now + rule.time(state, r.configuration) + r.duration + rule.reset
                <= closing
                for state in free
            )
            for r in requests.values()
        )
        if choices > 1 and (policy in ("GA-Fair", "Random") or diagnostics is not None):
            order = search_group(
                group,
                policy,
                list(orders.values()),
                releases,
                running,
                seed,
                index,
                stats,
                diagnostics,
            )
        for uid, machine, minute, start, end in group.schedule(
            order, releases, estimates, policy == "Setup-Aging"
        ):
            slots.append(
                Slot(requests[uid], units[machine], minute, end, start - minute)
            )
    return sorted(slots, key=lambda slot: (slot.start, slot.machine.id))


def search_group(
    group, policy, seeds, releases, running, seed, index, stats, diagnostics
):
    config = group.config
    runs = config.monte_carlo_runs
    streams = np.random.SeedSequence([seed, 2, group.now, index]).spawn(3)
    rng = np.random.default_rng(streams[0])
    samples = {i: durations(group.requests[i], rng, runs).tolist() for i in seeds[0]}
    ready = {}
    for minute, machine, state in releases:
        if machine in running:
            job, start = running[machine]
            elapsed = max(0, group.now - start)
            ready[machine] = (
                start + durations(job, rng, runs, elapsed) + group.rule.reset
            ).tolist()
        else:
            ready[machine] = [minute] * runs
    scenarios = [
        (
            [(ready[m][j], m, state) for _, m, state in releases],
            {i: values[j] for i, values in samples.items()},
        )
        for j in range(runs)
    ]
    diagnostic = diagnostics is not None and len(samples) <= 6
    signatures = set() if diagnostic else None
    score = group.objective(scenarios, signatures)
    genetic = policy != "Random"
    best, data = optimize(
        seeds,
        score,
        config,
        np.random.default_rng(streams[1 if genetic else 2]),
        genetic,
    )
    if diagnostic:
        other, other_data = optimize(
            seeds,
            score,
            config,
            np.random.default_rng(streams[2 if genetic else 1]),
            not genetic,
        )
        optimum = min(map(score, permutations(seeds[0])))
        reduced = replace(config, evaluation_budget=20)
        smaller, _ = optimize(
            seeds, score, reduced, np.random.default_rng(streams[1]), True
        )
        ga, random = (best, other) if genetic else (other, best)
        diagnostics.append(
            dict(
                minute=group.now,
                equipment=next(iter(group.requests.values())).equipment,
                size=len(samples),
                orders=factorial(len(samples)),
                effective=len(signatures),
                budget20=score(smaller),
                optimal=optimum,
                genetic=score(ga),
                random=score(random),
                heuristic=min(map(score, seeds)),
                **(data if genetic else other_data),
            )
        )
    for field in (
        "evaluations",
        "matched_budget",
        "duplicates_avoided",
        "generations",
        "offspring",
        "offspring_improvements",
        "initial_fitness",
        "final_fitness",
    ):
        stats[field] = stats.get(field, 0) + data[field]
    stats["improved"] = max(stats["improved"], data["improved"])
    if data["progression"]:
        # Combine improvements from simultaneous independent groups.
        previous = list(map(float, stats.get("progression", "").split())) or [0.0]
        current = list(map(float, data["progression"].split()))
        combined = [
            previous[min(i, len(previous) - 1)] + current[min(i, len(current) - 1)]
            for i in range(max(len(previous), len(current)))
        ]
        stats["progression"] = " ".join(map(str, combined))
    return best
