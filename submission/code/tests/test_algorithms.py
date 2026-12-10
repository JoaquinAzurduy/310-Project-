"""Tests: hand-checked answers, edge cases, an independent reference, and brute force vs LSH.

Run from code/:  python -m pytest -q
"""
import random

import numpy as np
import pytest

from fridge import LSHIndex, Recipe, brute_force_top_k, jaccard, load_recipes
from fridge.common import recall_at_k
from fridge.data import DATA_FILE, Normalizer
from fridge.lsh import MinHasher


def R(name, ings):
    return Recipe(name, frozenset(ings), 4.0, 1)


# A small collection whose answers are worked out by hand in the comments.
FRIDGE = frozenset({"egg", "milk", "cheese"})
KITCHEN = {
    1: R("omelet", {"egg", "milk", "cheese"}),                     # J = 3/3 = 1.00
    2: R("quiche", {"egg", "milk", "cheese", "crust", "ham"}),     # J = 3/5 = 0.60
    3: R("pancake", {"egg", "milk", "banana"}),                    # J = 2/4 = 0.50
    4: R("mac and cheese", {"milk", "cheese", "pasta"}),           # J = 2/4 = 0.50, ties with 3
    5: R("custard", {"egg", "milk", "vanilla", "nutmeg"}),         # J = 2/5 = 0.40
    6: R("cheese toast", {"cheese", "bread", "garlic"}),           # J = 1/5 = 0.20
    7: R("salad", {"lettuce", "tomato"}),                          # J = 0: no shared ingredient
    8: R("french toast", {"egg", "milk", "bread", "cinnamon"}),    # J = 2/5 = 0.40, ties with 5
}
EXPECTED = [(1, 1.0), (2, 0.6), (3, 0.5), (4, 0.5), (5, 0.4), (8, 0.4), (6, 0.2)]


def random_kitchen(n, vocab=60, seed=0):
    rng = random.Random(seed)
    names = [f"item{i}" for i in range(vocab)]
    return {rid: R(f"r{rid}", rng.sample(names, rng.randint(2, 10))) for rid in range(1, n + 1)}, names


def test_jaccard_by_hand():
    assert jaccard(FRIDGE, KITCHEN[2].ingredients) == pytest.approx(3 / 5)
    assert jaccard(FRIDGE, KITCHEN[7].ingredients) == 0.0


# ---- Brute force -----------------------------------------------------------------
def test_brute_force_hand_checked_answer():
    got = brute_force_top_k(FRIDGE, KITCHEN, k=10)
    assert [rid for rid, _ in got] == [rid for rid, _ in EXPECTED]      # salad (J = 0) left out
    assert [s for _, s in got] == pytest.approx([s for _, s in EXPECTED])
    # Ties go to the smaller id: 3 before 4, and 5 (not 8) takes the 5th place.
    assert [rid for rid, _ in brute_force_top_k(FRIDGE, KITCHEN, k=5)] == [1, 2, 3, 4, 5]


def test_brute_force_edge_cases():
    assert brute_force_top_k(frozenset(), KITCHEN, 5) == []                      # empty fridge
    assert brute_force_top_k(frozenset({"dragonfruit"}), KITCHEN, 5) == []       # item no recipe uses
    assert brute_force_top_k(FRIDGE, KITCHEN, 0) == []                           # k = 0
    assert brute_force_top_k(FRIDGE, {}, 10) == []                               # no recipes
    assert brute_force_top_k(frozenset({"lettuce"}), KITCHEN, 50) == [(7, 0.5)]  # k > matches


def test_brute_force_matches_full_sort_reference():
    """Independent check: score every recipe with set operations, then sort the whole list."""
    recipes, names = random_kitchen(3000)
    rng = random.Random(1)
    for _ in range(50):
        fridge = frozenset(rng.sample(names, rng.randint(1, 5)))
        rows = sorted((-len(fridge & r.ingredients) / len(fridge | r.ingredients), rid)
                      for rid, r in recipes.items() if fridge & r.ingredients)
        assert brute_force_top_k(fridge, recipes, 10) == [(rid, -neg) for neg, rid in rows[:10]]


# ---- MinHash and LSH ---------------------------------------------------------------
def test_signature_estimates_jaccard():
    h = MinHasher(num_hashes=1000)
    a = {f"x{i}" for i in range(60)}
    b = {f"x{i}" for i in range(30, 90)}              # J = 30/90 = 1/3
    assert float(np.mean(h.signature(a) == h.signature(b))) == pytest.approx(1 / 3, abs=0.05)


def test_lsh_scores_are_exact():
    recipes, names = random_kitchen(3000, seed=2)
    idx = LSHIndex(recipes)
    assert idx.top_k(FRIDGE, 1) == []                  # none of these recipes use egg, milk or cheese
    rng = random.Random(3)
    for _ in range(30):
        fridge = frozenset(rng.sample(names, 3))
        for rid, score in idx.top_k(fridge, 10):
            assert score == pytest.approx(jaccard(fridge, recipes[rid].ingredients))


def test_lsh_equals_brute_force_when_every_recipe_is_a_candidate():
    # One row per band and many bands: any shared ingredient almost surely shares a bucket.
    idx = LSHIndex(KITCHEN, num_hashes=64, bands=64)
    assert idx.top_k(FRIDGE, 10) == brute_force_top_k(FRIDGE, KITCHEN, 10)
    assert LSHIndex(KITCHEN).top_k(FRIDGE, 1) == [(1, 1.0)]       # J = 1: every band matches


def test_lsh_edge_cases():
    idx = LSHIndex(KITCHEN)
    assert idx.indexed == len(KITCHEN)
    assert idx.top_k(frozenset(), 5) == []
    assert idx.top_k(frozenset({"dragonfruit"}), 5) == []
    assert idx.top_k(FRIDGE, 0) == []
    with pytest.raises(ValueError):
        LSHIndex(KITCHEN, num_hashes=100, bands=42)                # bands must divide the hashes


def test_recall_at_k_handles_ties():
    exact = [(1, 0.375), (2, 0.375), (3, 0.333)]
    assert recall_at_k(exact, exact) == 1.0
    assert recall_at_k(exact, [(1, 0.375), (2, 0.375), (9, 0.333)]) == 1.0          # other recipe, same score
    assert recall_at_k(exact, [(3, 0.333), (8, 0.333), (9, 0.333)]) == pytest.approx(1 / 3)  # 3 ties, 1 slot
    assert recall_at_k(exact, [(1, 0.375), (7, 0.2)]) == pytest.approx(1 / 3)      # below 3rd never counts
    assert recall_at_k(exact, []) == 0.0


# ---- Data ------------------------------------------------------------------------------
def test_fridge_input_is_normalized_like_the_data():
    norm = Normalizer({"egg", "cheddar cheese"})
    assert norm.fridge(["Large Eggs", "Cheddar Cheese (shredded)", "salt", "olive oil"]) == {"egg", "cheddar cheese"}


@pytest.mark.skipif(not DATA_FILE.exists(), reason="recipes_rated_3_5.csv is not in the code folder")
def test_data_file_has_only_3_5_star_recipes():
    recipes, _ = load_recipes()
    assert len(recipes) == 215_240
    assert all(r.rating is not None and r.rating >= 3.5 and r.ingredients for r in recipes.values())
