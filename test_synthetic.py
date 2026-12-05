import numpy as np
import pytest

from brute_force import top_k_brute
from inverted_index import InvertedIndex
from synthetic import fit_frequencies, generate_recipes, make_synthetic

REAL = {
    1: ("omelet", frozenset({"egg", "milk", "salt"})),
    2: ("pancakes", frozenset({"egg", "milk", "flour", "salt"})),
    3: ("toast", frozenset({"bread", "butter"})),
    4: ("fried egg", frozenset({"egg", "salt"})),
}


def test_fit_frequencies_most_common_first():
    names, shares = fit_frequencies(REAL)
    assert names[:2] == ["egg", "salt"]          # both in 3 of 4; ties sorted by name
    assert shares[:3].tolist() == [0.75, 0.75, 0.5]
    assert dict(zip(names, shares))["bread"] == 0.25


def test_generate_format_and_ids():
    names, shares = fit_frequencies(REAL)
    fake = generate_recipes(50, names, shares, seed=1)
    assert sorted(fake) == list(range(50))
    for name, ings in fake.values():
        assert isinstance(name, str) and isinstance(ings, frozenset)
        assert ings <= set(names)


def test_same_seed_same_database():
    names, shares = fit_frequencies(REAL)
    assert generate_recipes(100, names, shares, seed=7) == generate_recipes(100, names, shares, seed=7)
    assert generate_recipes(100, names, shares, seed=7) != generate_recipes(100, names, shares, seed=8)


def test_shares_and_average_size_match_the_model():
    names = ["salt", "egg", "milk", "saffron"]
    shares = np.array([0.5, 0.2, 0.1, 0.01])
    n = 20_000
    fake = generate_recipes(n, names, shares, seed=310)
    for name, p in zip(names, shares):
        observed = sum(name in ings for _n, ings in fake.values()) / n
        assert observed == pytest.approx(p, abs=0.01)   # binomial noise is ~0.0035
    avg_size = sum(len(ings) for _n, ings in fake.values()) / n
    assert avg_size == pytest.approx(shares.sum(), abs=0.02)


def test_make_synthetic_from_given_source():
    fake = make_synthetic(30, source=REAL, seed=2)
    assert len(fake) == 30


def test_search_methods_work_on_synthetic_data():
    fake = make_synthetic(2_000, source=REAL, seed=3)
    index = InvertedIndex(fake)
    for fridge in [{"egg"}, {"milk", "bread"}, {"butter", "flour", "salt"}]:
        assert index.top_k(fridge, 10) == top_k_brute(fridge, fake, 10)
