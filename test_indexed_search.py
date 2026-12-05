import random

from api.indexed_search import IndexedSearch
from brute_force import top_k_brute


def _random_recipes(n=3000, vocab=60, seed=7):
    rng = random.Random(seed)
    names = [f"ing{i}" for i in range(vocab)]
    weights = [1 / (i + 1) for i in range(vocab)]  # a few very common ingredients, like real data
    recipes = {}
    for rid in rng.sample(range(10 * n), n):
        size = rng.randint(1, 12)
        ings = frozenset(rng.choices(names, weights, k=size))
        recipes[rid] = (f"Recipe {rid}", ings)
    return recipes, names


def test_matches_brute_force_on_random_fridges():
    recipes, names = _random_recipes()
    index = IndexedSearch(recipes)
    rng = random.Random(1)
    for _ in range(300):
        fridge = rng.sample(names, rng.randint(1, 6))
        k = rng.choice([1, 5, 10, 25])
        fast = [(rid, name) for rid, name, _overlap in index.nearest_recipes(fridge, k)]
        brute = [(rid, name) for rid, name, _score in top_k_brute(fridge, recipes, k)]
        assert fast == brute


def test_unknown_items_and_too_few_matches():
    recipes = {1: ("A", frozenset({"egg", "milk"})), 2: ("B", frozenset({"egg"})), 3: ("C", frozenset({"rice"}))}
    index = IndexedSearch(recipes)
    assert index.nearest_recipes(["egg", "unobtainium"], 10) == [(2, "B", 1), (1, "A", 1)]
    assert index.nearest_recipes(["egg", "milk"], 10) == [(1, "A", 2), (2, "B", 1)]
    assert index.nearest_recipes(["unobtainium"], 10) == []
