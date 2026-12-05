"""Three ways to define the "best" recipe for a fridge (issue #8, A4).

Every scorer takes (fridge, ingredients) as sets of normalized names and
returns a number where HIGHER IS BETTER, so brute force, the inverted index
and the demo all rank with the same code.

  most_used       how many fridge items the recipe uses
  fewest_missing  how few ingredients you still have to buy
  weighted        like fewest_missing, but a missing pantry basic
                  (salt, oil, flour...) costs BASIC_COST instead of 1

Each scorer adds a tiny second term (TIE) to break ties sensibly: among
recipes that use 3 fridge items, the one missing fewer things ranks first;
among recipes missing 2 things, the one using more fridge items ranks first.
TIE is small enough never to override the main score.

A recipe only counts as a match if it uses at least one fridge item
(matches() below). Without that rule, "fewest missing" would recommend
two-ingredient recipes that have nothing to do with your fridge.
"""
import heapq

TIE = 1e-3          # recipes have far fewer than 1 / TIE ingredients
BASIC_COST = 0.2    # cost of a missing pantry basic in the weighted score
OTHER_COST = 1.0    # cost of any other missing ingredient

# Shelf-stable items most kitchens already have (normalized names).
PANTRY_BASICS = frozenset({
    "salt", "black pepper", "water", "sugar", "brown sugar", "flour",
    "butter", "olive oil", "vegetable oil", "canola oil", "oil",
    "cooking spray", "baking soda", "baking powder", "vanilla",
    "vanilla extract", "garlic powder", "onion powder", "cornstarch",
})


def matches(fridge, ingredients):
    """True if the recipe uses at least one fridge item."""
    return not fridge.isdisjoint(ingredients)


def score_most_used(fridge, ingredients):
    used = len(fridge & ingredients)
    missing = len(ingredients) - used
    return used - TIE * missing


def score_fewest_missing(fridge, ingredients):
    used = len(fridge & ingredients)
    missing = len(ingredients) - used
    return -missing + TIE * used


def missing_cost(fridge, ingredients):
    """Sum of costs of the ingredients you would have to buy."""
    basics = others = 0
    for item in ingredients:
        if item in fridge:
            continue
        if item in PANTRY_BASICS:
            basics += 1
        else:
            others += 1
    # Counting first and multiplying once gives the same float no matter
    # what order the set is iterated in.
    return basics * BASIC_COST + others * OTHER_COST


def score_weighted(fridge, ingredients):
    used = len(fridge & ingredients)
    return -missing_cost(fridge, ingredients) + TIE * used


SCORERS = {
    "most_used": score_most_used,
    "fewest_missing": score_fewest_missing,
    "weighted": score_weighted,
}


def best_k(scored, k):
    """scored: iterable of (score, recipe_id, name).

    Returns the k best as [(recipe_id, name, score), ...], best first.
    Equal scores are ordered by recipe id so results are repeatable.
    Keeps a heap of size k: O(n log k) time, O(k) memory.
    """
    best = heapq.nsmallest(k, scored, key=lambda t: (-t[0], t[1]))
    return [(rid, name, score) for score, rid, name in best]
