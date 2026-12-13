from dataclasses import dataclass

from modules.config import LAB_MINUTES


@dataclass(frozen=True)
class Request:
    id: int
    submission_order: int
    equipment: str
    duration: int
    deadline: int
    urgency: int
    show_probability: float
    overrun_probability: float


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
class Reservation:
    request: Request
    machine: Machine
    start: int
    end: int
    buffer: int


@dataclass(frozen=True)
class Schedule:
    reservations: tuple[Reservation, ...]
    unscheduled: tuple[Request, ...]


@dataclass(frozen=True)
class Arrival:
    id: int
    arrival: int
    equipment: str
    duration: int
    deadline: int
    urgency: int
    overrun_probability: float


@dataclass(frozen=True)
class QueueRequest:
    id: int
    arrival: int
    equipment: str
    duration: int
    overrun_probability: float
    overrun_min: float = 0.10
    overrun_max: float = 0.40


@dataclass(frozen=True)
class Slot:
    request: Arrival | QueueRequest
    machine: Machine
    start: int
    end: int
