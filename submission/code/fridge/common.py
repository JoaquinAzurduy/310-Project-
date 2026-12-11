"""Pieces both algorithms share: Jaccard similarity and keeping the top k.

Line numbers refer to the pseudocode in the report (Algorithm 1).
"""
import heapq

def jaccard(fridge, ingredients):
    common = 0
    for item in fridge:
        if item in ingredients:
            common += 1
    if common == 0:
        return 0.0
    return common / (len(fridge) + len(ingredients) - common)   # line 7


class TopK:
    """The k best (score, recipe id) pairs seen so far.

    A min-heap of size k with the worst kept pair on top (Algorithm 1, lines 1 and 8-9).
    "Better" means a higher score, then a smaller recipe id, so ties always break the same way.
    """

    def __init__(self, k):
        self.k = k
        self.heap = []

    def offer(self, score, rid):
        entry = (score, -rid)
        if len(self.heap) < self.k:
            heapq.heappush(self.heap, entry)
        elif entry > self.heap[0]:
            heapq.heapreplace(self.heap, entry)

    def best_first(self):
        """[(recipe_id, score), ...] with the best first (line 10)."""
        return [(-neg_id, score) for score, neg_id in sorted(self.heap, reverse=True)]
