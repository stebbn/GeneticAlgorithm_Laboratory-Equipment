"""The same priority orders seed both search methods."""


def aging_priority(request, setup, now, aging_constant):
    age = now - request.arrival
    return (
        (setup + request.duration) / (1 + age / aging_constant),
        request.arrival,
        request.id,
    )


def priority_orders(requests, rule, state, now, aging_constant):
    arrivals = sorted(requests, key=lambda r: (r.arrival, r.id))
    shortest = sorted(arrivals, key=lambda r: r.duration)
    aging = sorted(arrivals, key=lambda r: aging_priority(r, 0, now, aging_constant))
    setup = sorted(
        arrivals,
        key=lambda r: aging_priority(
            r, rule.time(state, r.configuration), now, aging_constant
        ),
    )
    return {
        "FCFS": tuple(r.id for r in arrivals),
        "SPT": tuple(r.id for r in shortest),
        "Aging-SPT": tuple(r.id for r in aging),
        "Setup-Aging": tuple(r.id for r in setup),
    }
