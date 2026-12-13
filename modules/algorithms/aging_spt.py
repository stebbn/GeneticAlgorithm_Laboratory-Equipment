def aging_priority(request, now, aging_constant):
    age = now - request.arrival
    return request.duration / (1 + age / aging_constant)


def order_requests(waiting, now=0, aging_constant=60):
    return sorted(
        waiting,
        key=lambda request: (
            aging_priority(request, now, aging_constant),
            request.arrival,
            request.id,
        ),
    )
