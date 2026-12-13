from dataclasses import dataclass


@dataclass(frozen=True)
class GAConfig:
    population_size: int = 30
    generations: int = 50
    tournament_size: int = 3

    crossover_rate: float = 0.8
    mutation_rate: float = 0.1

    elite_count: int = 1

    monte_carlo_runs: int = 40
    shared_projection: bool = True
    threshold: float | None = None
    wait_weight: float = 0.45
    starvation_weight: float = 0.35
    incomplete_weight: float = 0.20
    aging_constant: float = 60
    short_boundary: int = 45
    long_boundary: int = 90

    def prolonged_threshold(self, horizon):
        threshold = min(120, horizon - 1) if self.threshold is None else self.threshold
        if not 0 <= threshold < horizon:
            raise ValueError(
                "Threshold must be nonnegative and below operating minutes"
            )
        return threshold

    def __post_init__(self):
        from math import isclose, isfinite

        weights = (self.wait_weight, self.starvation_weight, self.incomplete_weight)
        if min(weights) < 0 or not isclose(sum(weights), 1):
            raise ValueError("Objective weights must be nonnegative and sum to one")
        if (
            not isfinite(self.aging_constant)
            or self.aging_constant <= 0
            or not 0 < self.short_boundary <= self.long_boundary
        ):
            raise ValueError("Invalid aging constant or duration boundaries")

    def band(self, duration):
        if duration < self.short_boundary:
            return "short"
        return "long" if duration > self.long_boundary else "medium"


CAPACITIES = {
    "limited": {"Printer": 2, "Microscope": 1, "Workstation": 1},
    "expanded": {"Printer": 3, "Microscope": 2, "Workstation": 2},
}

# Synthetic scenario settings: show probability range, overrun probability range.
DISRUPTIONS = {
    # ( (showup_min, showup_high), (overrun_min, overrun_high) )
    "low": ((0.94, 0.99), (0.03, 0.12)),
    "moderate": ((0.80, 0.95), (0.15, 0.35)),
    "high": ((0.60, 0.85), (0.35, 0.65)),
}

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "docs" / "results"
LAB_MINUTES = 480
QUICK_GA = GAConfig(population_size=10, generations=8, monte_carlo_runs=12)
