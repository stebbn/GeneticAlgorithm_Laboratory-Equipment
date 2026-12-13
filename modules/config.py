from dataclasses import dataclass
from math import isclose, isfinite
from pathlib import Path


@dataclass(frozen=True)
class GAConfig:
    population_size: int = 10
    tournament_size: int = 3

    crossover_rate: float = 0.8
    mutation_rate: float = 0.1

    elite_count: int = 1

    monte_carlo_runs: int = 12
    evaluation_budget: int = 80
    preparation_weight: float = 0.0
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
        if not (
            1 <= self.elite_count <= self.population_size
            and 1 <= self.tournament_size <= self.population_size
            and self.monte_carlo_runs >= 1
            and 0 <= self.mutation_rate <= 1
            and 0 <= self.crossover_rate <= 1
        ):
            raise ValueError("Invalid GA configuration")

        weights = (
            self.wait_weight,
            self.starvation_weight,
            self.incomplete_weight,
            self.preparation_weight,
        )
        if self.evaluation_budget < 1 or not 0 <= self.preparation_weight < 1:
            raise ValueError("Invalid evaluation budget or preparation weight")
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


DEFAULT_MACHINES = {"Microscope": 2, "Spectrophotometer": 1, "Centrifuge": 1}
DEFAULT_GA = GAConfig()
DEFAULT_EARLY = 0.20
DEFAULT_LATE = 0.30
DURATION_CHANGE = (0.10, 0.40)
LAB_MINUTES = 480
RESULTS = Path(__file__).resolve().parents[1] / "docs" / "results"
