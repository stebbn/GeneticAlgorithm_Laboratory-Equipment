import numpy as np

from .genetic.evolution import evolve


def order_requests(search):
    if search.queue and search.config.shared_projection:
        from .ga_fair import make_fitness as shared_fitness

        return evolve(search, shared_fitness(search))
    return evolve(search, make_fitness(search))


def make_fitness(search):
    initial, service, closing = search.initial, search.service, search.closing
    queue = search.queue
    decode = search.decode

    def score(ids):
        available = initial.copy()
        on_time = finished = saved_wait = 0
        for slot in decode(ids):
            r = slot.request

            starts = available[slot.machine.id]
            fits = starts + r.duration <= closing
            ends = starts + service[r.id]
            available[slot.machine.id] = np.where(fits, ends, starts)
            finished += int(np.count_nonzero(fits & (ends <= closing)))
            if not queue:
                on_time += int(
                    np.count_nonzero(fits & (ends <= min(closing, r.deadline)))
                )

            saved_wait += int(np.where(fits, closing - starts, 0).sum())
        return (saved_wait, finished) if queue else (on_time, finished, saved_wait)

    return score
