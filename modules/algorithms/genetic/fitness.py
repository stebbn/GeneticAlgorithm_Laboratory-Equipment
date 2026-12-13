class FitnessCache:
    def __init__(self, evaluate):
        self.evaluate = evaluate
        self.scores = {}
        self.hits = 0

    def __call__(self, order):
        if order in self.scores:
            self.hits += 1
        else:
            self.scores[order] = self.evaluate(order)
        return self.scores[order]
