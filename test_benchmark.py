import csv

import pytest

from benchmark import (FIELDS, TRACK_A_METHODS, make_queries, nested_order,
                       run_benchmark, time_method)
from scoring import PANTRY_BASICS


def fake_db(n):
    """n recipes, each with 5 ingredients: 4 fridge-type items and salt."""
    return {i: (f"recipe {i}", frozenset({f"a{i % 7}", f"b{i % 5}", f"c{i % 3}", f"d{i % 11}", "salt"}))
            for i in range(n)}


def test_make_queries_are_realistic_and_repeatable():
    recipes = fake_db(100)
    queries = make_queries(recipes, n=30, seed=1)
    assert len(queries) == 30
    for fridge in queries:
        assert 3 <= len(fridge) <= 4
        assert fridge.isdisjoint(PANTRY_BASICS)                       # no salt in the fridge
        assert any(fridge <= ings for _name, ings in recipes.values())  # items from one recipe
    assert make_queries(recipes, n=30, seed=1) == queries


def test_make_queries_needs_big_enough_recipes():
    tiny = {1: ("toast", frozenset({"bread", "butter"}))}
    with pytest.raises(ValueError):
        make_queries(tiny, n=5)


def test_nested_order_rejects_sizes_bigger_than_the_data():
    with pytest.raises(ValueError):
        nested_order(fake_db(10), [5, 20])


def test_time_method_builds_and_queries_once_per_repeat():
    calls = {"setup": 0, "query": 0}

    def setup(recipes):
        calls["setup"] += 1

        def query(fridge):
            calls["query"] += 1
        return query

    queries = [frozenset({"a"}), frozenset({"b"}), frozenset({"c"})]
    build_ms, query_ms = time_method(setup, fake_db(10), queries, repeats=4)
    assert len(build_ms) == len(query_ms) == 4
    assert all(t >= 0 for t in build_ms + query_ms)
    assert calls["setup"] == 4
    assert calls["query"] == 4 * (len(queries) + 1)  # +1 warm-up per repeat


def test_run_benchmark_rows_csv_and_nested_sizes(tmp_path):
    seen = []

    def recording_method(recipes):
        seen.append(list(recipes))
        return lambda fridge: None

    out = tmp_path / "results" / "test.csv"
    rows = run_benchmark({"fake": recording_method}, fake_db(500), sizes=[400, 100, 200],
                         repeats=2, n_queries=5, out=out, verbose=False)

    assert [r["n_recipes"] for r in rows] == [100, 200, 400]   # sorted
    with open(out) as f:
        written = list(csv.DictReader(f))
    assert list(written[0]) == FIELDS
    assert len(written) == 3

    # 2 repeats per size; the smaller databases sit inside the bigger ones
    small, medium, large = (set(ids) for ids in (seen[0], seen[2], seen[4]))
    assert (len(small), len(medium), len(large)) == (100, 200, 400)
    assert small <= medium <= large
    # ...but each one keeps the recipes in their original (memory) order
    assert all(ids == sorted(ids) for ids in seen)


def test_track_a_methods_run_and_agree():
    recipes = fake_db(300)
    fridge = make_queries(recipes, n=1, seed=3)[0]
    brute = TRACK_A_METHODS["brute_force"](recipes)
    index = TRACK_A_METHODS["inverted_index"](recipes)
    assert brute(fridge) == index(fridge)
    assert brute(fridge)  # the fridge came from a recipe, so something matches
