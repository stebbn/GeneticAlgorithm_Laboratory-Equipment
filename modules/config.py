from dataclasses import dataclass


@dataclass(frozen=True)
class Weights:
    alpha: float = 0.25
    beta: float = 0.25
    gamma: float = 0.25
    delta: float = 0.25


@dataclass(frozen=True)
class GAConfig:
    population_size: int = 30
    generations: int = 50
    tournament_size: int = 3

    crossover_rate: float = 0.8
    mutation_rate: float = 0.1

    elite_count: int = 1

    monte_carlo_runs: int = 40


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
RESULTS = ROOT / "results"
LAB_MINUTES = 480
DEADLINES = (90, 480)
VOLUMES = (20, 40, 60)
QUICK_GA = GAConfig(population_size=10, generations=8, monte_carlo_runs=12)
