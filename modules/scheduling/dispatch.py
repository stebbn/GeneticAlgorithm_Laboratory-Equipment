from .models import Slot


def decode_live(order, machines, ready, closing):
    available = ready.copy()
    slots = []
    for request in order:
        compatible = (m for m in machines if m.equipment == request.equipment)
        machine = min(compatible, key=lambda m: (available[m.id], m.id), default=None)
        if machine is None:
            continue
        start = available[machine.id]
        end = start + request.duration
        if end <= closing:
            slots.append(Slot(request, machine, start, end))
            available[machine.id] = end
    return slots
