import pytest

from jaccard_brute import nearest_recipes
from lsh import (LSHIndex, build_index, candidate_probability, lsh_nearest,
                 threshold, valid_band_choices)
from minhash import MinHasher, build_signatures


def pair(j, union_size=20):
    """Two sets whose true Jaccard similarity is j."""
    inter = round(j * union_size)
    rest = union_size - inter
    half = rest // 2
    common = {f"c{i}" for i in range(inter)}
    return (common | {f"a{i}" for i in range(half)},
            common | {f"b{i}" for i in range(rest - half)})


def test_bands_must_divide_num_hashes():
    with pytest.raises(ValueError):
        LSHIndex(num_hashes=128, bands=30)


def test_probability_endpoints_and_increasing():
    assert candidate_probability(0.0, 32, 4) == 0.0
    assert candidate_probability(1.0, 32, 4) == 1.0
    ps = [candidate_probability(s / 10, 32, 4) for s in range(11)]
    assert ps == sorted(ps)


def test_threshold_formula():
    assert threshold(32, 4) == pytest.approx(0.4204, abs=1e-3)


def test_valid_band_choices():
    choices = valid_band_choices(128)
    assert (32, 4) in choices and (16, 8) in choices
    assert all(b * r == 128 for b, r in choices)


def test_identical_sets_are_candidates():
    h = MinHasher(128)
    idx = LSHIndex(128, 32)
    sig = h.signature({"egg", "milk", "flour"})
    idx.add("a", sig)
    assert "a" in idx.candidates(sig)


def test_disjoint_sets_are_not_candidates():
    h = MinHasher(128)
    idx = LSHIndex(128, 32)
    idx.add("a", h.signature({"egg", "milk", "flour"}))
    assert "a" not in idx.candidates(h.signature({"beef", "salt", "onion"}))


def test_very_similar_pair_is_found():
    # J = 0.8: theory says P(candidate) is about 99.99999%
    a, b = pair(0.8)
    h = MinHasher(128, seed=3)
    idx = LSHIndex(128, 32)
    idx.add("a", h.signature(a))
    assert "a" in idx.candidates(h.signature(b))


def test_empty_set_is_skipped():
    h = MinHasher(128)
    idx = LSHIndex(128, 32)
    idx.add("empty", h.signature(set()))
    assert idx.candidates(h.signature(set())) == set()


def test_empirical_matches_theory():
    # J = 0.5, 32 bands x 4 rows: theory is about 0.873
    a, b = pair(0.5)
    trials, hits = 400, 0
    for seed in range(trials):
        h = MinHasher(128, seed=seed)
        idx = LSHIndex(128, 32)
        idx.add("a", h.signature(a))
        hits += "a" in idx.candidates(h.signature(b))
    assert abs(hits / trials - candidate_probability(0.5, 32, 4)) < 0.07


def test_lsh_nearest_matches_brute_force_on_small_example():
    recipes = {
        1: ("omelet", frozenset({"egg", "milk", "cheese"})),
        2: ("bread", frozenset({"flour", "water", "yeast"})),
        3: ("pancakes", frozenset({"flour", "egg", "milk"})),
        4: ("stew", frozenset({"beef", "onion", "carrot"})),
    }
    h = MinHasher(128)
    index = build_index(build_signatures(recipes, h), 128, 32)
    q = {"egg", "milk", "cheese"}
    result = lsh_nearest(q, recipes, index, h, k=2)
    assert result[0] == nearest_recipes(q, recipes, k=1)[0]
    assert all(len(r) == 3 for r in result)
