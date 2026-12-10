"""Pieces both algorithms share: Jaccard similarity, keeping the top k, and recall@k.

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


def recall_at_k(exact, approx, places=9):
    """Share of the exact top k that an approximate top k recovers, with ties handled fairly.

    exact and approx are [(recipe_id, score), ...] lists, best first, and approx's scores are
    exact Jaccard values. Let s_k be the k-th best exact score.
      - A returned recipe scoring above s_k is one of the exact top k, so it always counts.
      - Recipes tied at s_k are interchangeable: the exact list kept only some of them (by id).
        A returned recipe at s_k counts, but only up to the number of s_k slots in the exact list.
      - A returned recipe below s_k never counts.
    So returning three 0.33 recipes when the exact top 3 is 0.375, 0.375, 0.33 scores 1/3, not 3/3.
    """
    if not exact:
        return 1.0
    kth = round(exact[-1][1], places)
    above = sum(1 for _, s in approx if round(s, places) > kth)
    at_k = sum(1 for _, s in approx if round(s, places) == kth)
    slots_at_k = sum(1 for _, s in exact if round(s, places) == kth)
    return (above + min(at_k, slots_at_k)) / len(exact)
