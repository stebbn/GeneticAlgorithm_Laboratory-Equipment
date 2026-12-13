"""Fixed unique-evaluation budget for one equipment queue."""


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


def optimize(seeds, evaluate, config, rng, genetic):
    """Maximize negative cost. GA and Random start from the same heuristic orders."""
    base = seeds[0]
    # A queue of n requests has only n! distinct orders.
    budget = 1
    for factor in range(2, len(base) + 1):
        budget = min(config.evaluation_budget, budget * factor)
        if budget == config.evaluation_budget:
            break
    scores = {}
    duplicates = offspring = improvements = 0
    history = []

    def score(order):
        if order not in scores:
            scores[order] = -evaluate(order)
        return scores[order]

    for order in seeds:
        if len(scores) == budget:
            break
        score(order)
    initial = max(scores.values())
    population = list(scores)
    generation = 0
    # Repeated offspring reuse cached fitness. After a stagnant generation
    # inject a random permutation so even converged populations make progress.
    while len(scores) < budget:
        size = len(scores)
        if genetic and len(population) >= config.population_size:
            ranked = sorted(population, key=score, reverse=True)
            population = ranked[: config.elite_count]
            generation += 1
            while len(population) < config.population_size and len(scores) < budget:
                child = tournament_selection(ranked, score, rng, config)
                if rng.random() < config.crossover_rate:
                    parent = tournament_selection(ranked, score, rng, config)
                    child = order_crossover(child, parent, rng)
                if rng.random() < config.mutation_rate:
                    child = swap_mutation(child, rng)
                if child in scores:
                    duplicates += 1
                else:
                    offspring += 1
                    previous = max(scores.values())
                    if score(child) > previous:
                        improvements += 1
                population.append(child)
        if len(scores) == size:
            candidate = tuple(rng.permutation(base))
            while candidate in scores:
                duplicates += 1
                candidate = tuple(rng.permutation(base))
            score(candidate)
            if genetic:
                if len(population) >= config.population_size:
                    population.pop()
                population.append(candidate)
        if genetic and (generation or len(population) == config.population_size):
            history.append(max(scores.values()))
    best = max(scores, key=scores.get)
    return best, {
        "evaluations": len(scores),
        "matched_budget": budget,
        "duplicates_avoided": duplicates,
        "initial_fitness": initial,
        "final_fitness": scores[best],
        "improved": int(scores[best] > initial),
        "generations": generation,
        "offspring": offspring,
        "offspring_improvements": improvements,
        "progression": " ".join(map(str, [initial, *history, scores[best]]))
        if genetic
        else "",
    }
