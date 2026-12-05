"""Brute-force top-k recipe search (issue #9, A5).

The baseline: look at EVERY recipe, score the ones that use at least one
fridge item, keep the k best. Pseudocode and complexity:
docs/pseudocode/track_a.md
"""
from scoring import best_k, matches, score_most_used


def top_k_brute(fridge, recipes, k=10, score=score_most_used):
    """Return the k best matches as [(recipe_id, name, score), ...], best first.

    fridge:  normalized ingredient names (see normalize.normalize_ingredients)
    recipes: {recipe_id: (name, frozenset_of_ingredients)}
    score:   one of the functions in scoring.SCORERS
    """
    fridge = frozenset(fridge)
    scored = (
        (score(fridge, ings), rid, name)
        for rid, (name, ings) in recipes.items()  # all N recipes
        if matches(fridge, ings)
    )
    return best_k(scored, k)
