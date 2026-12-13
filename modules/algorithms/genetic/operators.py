def order_crossover(first, second, rng):
    if len(first) < 2:
        return first

    left, right = sorted(rng.choice(len(first), size=2, replace=False))
    stop = right + 1
    segment = first[left:stop]
    kept = set(segment)
    fill = tuple(gene for gene in second[stop:] + second[:stop] if gene not in kept)
    suffix_size = len(first) - stop
    return fill[suffix_size:] + segment + fill[:suffix_size]


def swap_mutation(order, rng):
    if len(order) < 2:
        return order

    first, second = rng.choice(len(order), size=2, replace=False)
    child = list(order)
    child[first], child[second] = child[second], child[first]
    return tuple(child)


def tournament_selection(ranked, score, rng, config):
    indices = rng.choice(len(ranked), config.tournament_size, replace=False)
    return max((ranked[i] for i in indices), key=score)
