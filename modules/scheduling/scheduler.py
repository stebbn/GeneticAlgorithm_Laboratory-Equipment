from collections import defaultdict
from heapq import heapify, heappop, heappush

from modules.scheduling.models import Lab, Request, Reservation, Schedule


def fcfs_order(requests: tuple[Request, ...]) -> tuple[int, ...]:
    return tuple(
        r.id for r in sorted(requests, key=lambda r: (r.submission_order, r.id))
    )


def decode(
    order: tuple[int, ...], requests: tuple[Request, ...], lab: Lab, *, buffered: bool
) -> Schedule:
    by_id = {request.id: request for request in requests}
    if (
        len(by_id) != len(requests)
        or len(order) != len(requests)
        or set(order) != by_id.keys()
    ):
        raise ValueError("Expected a permutation of unique request IDs")
    queues = defaultdict(list)
    for machine in lab.machines:
        queues[machine.equipment].append((0, machine.id, machine))
    for queue in queues.values():
        heapify(queue)

    reservations = []
    unscheduled = []
    for request_id in order:
        request = by_id[request_id]
        queue = queues[request.equipment]

        buffer = (
            round(request.overrun_probability * request.duration * 0.25)
            if buffered
            else 0
        )

        if not queue or queue[0][0] + request.duration + buffer > lab.minutes:
            unscheduled.append(request)
            continue
        start, machine_id, machine = heappop(queue)
        end = start + request.duration

        reservations.append(Reservation(request, machine, start, end, buffer))
        heappush(queue, (end + buffer, machine_id, machine))
    return Schedule(tuple(reservations), tuple(unscheduled))
