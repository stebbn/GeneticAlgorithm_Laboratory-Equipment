from dataclasses import dataclass

from modules.config import DEFAULT_EARLY, DEFAULT_LATE, DURATION_CHANGE, LAB_MINUTES


@dataclass(frozen=True)
class Machine:
    id: str
    equipment: str


@dataclass(frozen=True)
class Lab:
    machines: tuple[Machine, ...]
    minutes: int = LAB_MINUTES

    @classmethod
    def from_counts(cls, counts: dict[str, int], minutes: int = LAB_MINUTES):
        return cls(
            tuple(
                Machine(f"{kind}-{i + 1:02}", kind)
                for kind, count in counts.items()
                for i in range(count)
            ),
            minutes,
        )


@dataclass(frozen=True)
class QueueRequest:
    id: int
    arrival: int
    equipment: str
    duration: int
    overrun_probability: float = DEFAULT_LATE
    overrun_min: float = DURATION_CHANGE[0]
    overrun_max: float = DURATION_CHANGE[1]

    early_return_probability: float = DEFAULT_EARLY
    early_min: float = DURATION_CHANGE[0]
    early_max: float = DURATION_CHANGE[1]
    configuration: str = "default"

    def __post_init__(self):
        validate_service(
            self.early_return_probability,
            self.overrun_probability,
            (self.early_min, self.early_max),
            (self.overrun_min, self.overrun_max),
        )


def validate_service(early, late, reduction, extra):
    from math import isfinite

    if not (0 <= early <= 1 and 0 <= late <= 1 and early + late <= 1):
        raise ValueError(
            "Early and late probabilities must be nonnegative and total at most 1."
        )
    if not 0 <= reduction[0] <= reduction[1] <= 1:
        raise ValueError("Early fractions must be ordered between 0 and 1.")
    if not 0 <= extra[0] <= extra[1] or not isfinite(extra[1]):
        raise ValueError("Overrun fractions must be finite, ordered and nonnegative.")


def return_type(estimate, actual):
    if actual < estimate:
        return "Early"
    return "Late" if actual > estimate else "Normal"


@dataclass(frozen=True)
class Slot:
    request: QueueRequest
    machine: Machine
    start: int
    end: int
    preparation: int = 0
