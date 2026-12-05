from jaccard_brute import jaccard, nearest_recipes


def test_identical_sets():
    assert jaccard({"a", "b"}, {"a", "b"}) == 1.0


def test_disjoint_sets():
    assert jaccard({"a"}, {"b"}) == 0.0


def test_empty_sets():
    assert jaccard(set(), set()) == 0.0


def test_partial_overlap():
    assert jaccard({"a", "b", "c"}, {"b", "c", "d"}) == 0.5


def test_nearest_ranking():
    recipes = {
        1: ("omelet", frozenset({"egg", "milk", "cheese"})),
        2: ("bread", frozenset({"flour", "water", "yeast"})),
        3: ("pancakes", frozenset({"flour", "egg", "milk"})),
    }
    results = nearest_recipes({"egg", "milk", "cheese"}, recipes, k=2)
    assert results[0][1] == "omelet"
    assert results[0][2] == 1.0
    assert len(results) == 2