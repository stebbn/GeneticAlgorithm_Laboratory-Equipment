import numpy as np

from modules.config import DEADLINES
from modules.scheduling.models import Request


def generate_requests(
    count: int,
    equipment: tuple[str, ...],
    seed: int,
    *,
    deadline_range=DEADLINES,
    show_range=(0.80, 0.95),
    overrun_range=(0.15, 0.35),
) -> tuple[Request, ...]:
    rng = np.random.default_rng(seed)

    return tuple(
        Request(
            i + 1,
            i + 1,
            str(rng.choice(equipment)),
            int(rng.integers(30, 106)),
            int(rng.integers(deadline_range[0], deadline_range[1] + 1)),
            int(rng.integers(1, 6)),
            float(rng.uniform(*show_range)),
            float(rng.uniform(*overrun_range)),
        )
        for i in range(count)
    )
