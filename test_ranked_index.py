import random

import pytest

from brute_force import top_k_brute
from data_loader import SAMPLE_PATH, load_recipes
from ranked_index import RankedIndex
from scoring import SCORERS


def _random_recipes(n=3000, vocab=60, seed=7):
    """Recipes over a small vocabulary with a few very common items, like real data,
    so there are many ties in overlap and size."""
    rng = random.Random(seed)
    names = [f"ing{i}" for i in range(vocab)]
    weights = [1 / (i + 1) for i in range(vocab)]
    recipes = {}
    for rid in rng.sample(range(10 * n), n):
        ings = frozenset(rng.choices(names, weights, k=rng.randint(1, 12)))
        recipes[rid] = (f"Recipe {rid}", ings)
    return recipes, names


def test_same_results_as_brute_force_on_random_fridges():
    recipes, names = _random_recipes()
    index = RankedIndex(recipes)
    rng = random.Random(1)
    for _ in range(400):
        fridge = rng.sample(names, rng.randint(1, 6))
        k = rng.choice([1, 5, 10, 25, 100])
        assert index.top_k(fridge, k) == top_k_brute(fridge, recipes, k)  # ids, names, scores


@pytest.mark.parametrize("rule", ["fewest_missing", "weighted"])
def test_other_scoring_rules_fall_back_to_the_inverted_index(rule):
    recipes, names = _random_recipes(n=800)
    index = RankedIndex(recipes)
    rng = random.Random(2)
    for _ in range(50):
        fridge = rng.sample(names, rng.randint(1, 4))
        assert index.top_k(fridge, 10, SCORERS[rule]) == top_k_brute(fridge, recipes, 10, SCORERS[rule])


def test_same_results_as_brute_force_on_the_real_sample():
    recipes = load_recipes(SAMPLE_PATH)
    index = RankedIndex(recipes)
    rng = random.Random(3)
    ids = sorted(recipes)
    for _ in range(100):
        items = sorted(recipes[rng.choice(ids)][1])
        fridge = rng.sample(items, min(len(items), rng.choice([3, 4])))
        assert index.top_k(fridge, 10) == top_k_brute(fridge, recipes, 10)


def test_unknown_items_empty_fridge_and_too_few_matches():
    recipes = {1: ("A", frozenset({"egg", "milk"})), 2: ("B", frozenset({"egg"})),
               3: ("C", frozenset({"rice"}))}
    index = RankedIndex(recipes)
    assert [r[0] for r in index.top_k(["egg", "unobtainium"], 10)] == [2, 1]
    assert [r[0] for r in index.top_k(["egg", "milk"], 10)] == [1, 2]
    assert index.top_k(["unobtainium"], 10) == []
    assert index.top_k([], 10) == []
    assert index.top_k(["egg"], 0) == []
