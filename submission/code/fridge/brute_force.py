"""Algorithm 1: brute-force top-k by Jaccard similarity.

Strategy: brute force (exhaustive search). Every recipe is scored exactly, and a heap of
size k keeps the best seen so far.

"""
from .common import TopK, jaccard


def brute_force_top_k(fridge, recipes, k=10):
    """fridge: set of normalized ingredient names. recipes: {recipe_id: Recipe}.

    Returns [(recipe_id, score), ...], best first: the exact top k among recipes that share
    an ingredient with the fridge.
    """
    fridge = frozenset(fridge)
    if not fridge or k <= 0:
        return []
    best = TopK(k)
    for rid, recipe in recipes.items():
        score = jaccard(fridge, recipe.ingredients)
        if score == 0.0:
            continue
        best.offer(score, rid)
    return best.best_first()
