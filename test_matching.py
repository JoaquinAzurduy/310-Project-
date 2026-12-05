"""Brute force and the inverted index must return exactly the same results."""
import random

import pytest

from brute_force import top_k_brute
from inverted_index import InvertedIndex
from scoring import SCORERS

RECIPES = {
    1: ("omelet", frozenset({"egg", "milk", "cheese"})),
    2: ("bread", frozenset({"flour", "water", "yeast", "salt"})),
    3: ("pancakes", frozenset({"flour", "egg", "milk", "sugar", "baking powder"})),
    4: ("chicken fried rice", frozenset({"chicken", "rice", "egg", "soy sauce", "green onion"})),
    5: ("simple syrup", frozenset({"sugar", "water"})),
}


def test_brute_force_finds_exact_match():
    assert top_k_brute({"egg", "milk", "cheese"}, RECIPES, k=1) == [(1, "omelet", 3.0)]


def test_recipes_without_fridge_items_are_never_returned():
    # "simple syrup" and "bread" miss only 2 and 4 items, but use no fridge item
    results = top_k_brute({"egg"}, RECIPES, k=10, score=SCORERS["fewest_missing"])
    assert {rid for rid, _name, _score in results} == {1, 3, 4}


def test_k_limits_results():
    assert len(top_k_brute({"egg", "flour"}, RECIPES, k=2)) == 2
    assert top_k_brute({"egg"}, RECIPES, k=0) == []


def test_unknown_ingredients_give_no_results():
    index = InvertedIndex(RECIPES)
    assert top_k_brute({"dragonfruit"}, RECIPES) == []
    assert index.top_k({"dragonfruit"}) == []


def test_index_posting_lists():
    index = InvertedIndex(RECIPES)
    assert sorted(index.postings["egg"]) == [1, 3, 4]
    assert sorted(index.postings["water"]) == [2, 5]


def test_index_candidates():
    index = InvertedIndex(RECIPES)
    assert index.candidates({"flour", "chicken"}) == {2, 3, 4}
    assert index.candidates(set()) == set()


def test_index_accepts_any_iterable_fridge():
    index = InvertedIndex(RECIPES)
    assert index.top_k(["egg", "milk", "cheese"], k=1) == [(1, "omelet", 3.0)]


def random_db(n, seed):
    """Synthetic recipes with skewed popularity, like real data: a few
    ingredients (including pantry basics) are very common, most are rare."""
    rng = random.Random(seed)
    vocab = ["salt", "water", "sugar", "flour", "butter"] + [f"ing{i}" for i in range(145)]
    weights = [1 / (rank + 1) for rank in range(len(vocab))]
    recipes = {}
    for rid in range(n):
        ings = frozenset(rng.choices(vocab, weights=weights, k=rng.randint(1, 12)))
        recipes[rid] = (f"recipe {rid}", ings)
    return recipes, vocab


@pytest.mark.parametrize("rule", sorted(SCORERS))
def test_index_and_brute_force_agree_on_random_queries(rule):
    recipes, vocab = random_db(2000, seed=310)
    index = InvertedIndex(recipes)
    score = SCORERS[rule]
    rng = random.Random(1)
    for _ in range(200):
        fridge = set(rng.sample(vocab, rng.randint(1, 4)))
        k = rng.choice([1, 5, 10, 50])
        assert index.top_k(fridge, k, score) == top_k_brute(fridge, recipes, k, score)
