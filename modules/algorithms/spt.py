def order_requests(waiting, now=0, aging_constant=60):
    return sorted(
        waiting, key=lambda request: (request.duration, request.arrival, request.id)
    )
