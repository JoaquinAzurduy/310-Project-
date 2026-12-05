import numpy as np

from jaccard_brute import jaccard
from minhash import (PRIME, MinHasher, build_signatures, estimate_jaccard,
                     expected_error)


def test_signature_length():
    h = MinHasher(num_hashes=64)
    assert len(h.signature({"egg", "milk"})) == 64


def test_identical_sets_estimate_one():
    h = MinHasher(128)
    s = h.signature({"egg", "milk", "flour"})
    assert estimate_jaccard(s, s) == 1.0


def test_disjoint_sets_estimate_near_zero():
    h = MinHasher(128)
    a = h.signature({"egg", "milk", "flour"})
    b = h.signature({"beef", "salt", "onion"})
    assert estimate_jaccard(a, b) < 0.05


def test_order_does_not_matter():
    h = MinHasher(128)
    a = h.signature(["egg", "milk", "flour"])
    b = h.signature(["flour", "egg", "milk"])
    assert np.array_equal(a, b)


def test_same_seed_same_signature():
    a = MinHasher(128, seed=7).signature({"egg", "milk"})
    b = MinHasher(128, seed=7).signature({"egg", "milk"})
    assert np.array_equal(a, b)


def test_empty_sets():
    h = MinHasher(32)
    empty = h.signature(set())
    assert estimate_jaccard(empty, empty) == 0.0
    assert estimate_jaccard(empty, h.signature({"egg"})) == 0.0


def test_estimate_close_to_truth():
    # True Jaccard = 10 / 20 = 0.5. With 512 hashes the typical error is
    # about 0.022, so 0.1 is more than four standard errors of slack.
    common = {f"c{i}" for i in range(10)}
    a = common | {f"a{i}" for i in range(5)}
    b = common | {f"b{i}" for i in range(5)}
    assert jaccard(a, b) == 0.5
    h = MinHasher(512, seed=1)
    assert abs(estimate_jaccard(h.signature(a), h.signature(b)) - 0.5) < 0.1


def test_more_hashes_means_smaller_expected_error():
    assert expected_error(0.5, 512) < expected_error(0.5, 128) < expected_error(0.5, 32)


def test_build_signatures():
    recipes = {1: ("omelet", frozenset({"egg", "milk"})),
               2: ("bread", frozenset({"flour", "water"}))}
    sigs = build_signatures(recipes, MinHasher(16))
    assert set(sigs) == {1, 2}
    assert all(len(s) == 16 for s in sigs.values())
    assert int(sigs[1].max()) < PRIME
