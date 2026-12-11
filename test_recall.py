import pytest

from lsh import build_index
from minhash import MinHasher, build_signatures
from recall import (evaluate, exact_results, make_queries, recall_at_k,
                    tie_aware_recall_at_k)

EXACT = [(1, "a", 0.9), (2, "b", 0.8), (3, "c", 0.7), (4, "d", 0.6)]


def test_perfect_recall():
    assert recall_at_k(EXACT, EXACT, 4) == 1.0
    assert tie_aware_recall_at_k(EXACT, EXACT, 4) == 1.0


def test_half_recall():
    approx = [(1, "a", 0.9), (2, "b", 0.8)]      # found 2 of the top 4
    assert recall_at_k(approx, EXACT, 4) == 0.5
    assert tie_aware_recall_at_k(approx, EXACT, 4) == 0.5


def test_no_results_means_zero_recall():
    assert recall_at_k([], EXACT, 4) == 0.0
    assert tie_aware_recall_at_k([], EXACT, 4) == 0.0


def test_ties_strict_vs_fair():
    # Three recipes tie at 0.5. Exact kept id 1, LSH returned id 2: just as good.
    exact = [(1, "a", 0.5), (2, "b", 0.5), (3, "c", 0.5)]
    approx = [(2, "b", 0.5)]
    assert recall_at_k(approx, exact, 1) == 0.0          # strict: a "miss"
    assert tie_aware_recall_at_k(approx, exact, 1) == 1.0  # fair: a hit


def test_lower_scores_do_not_count_in_fair_recall():
    approx = [(9, "z", 0.1)]
    assert tie_aware_recall_at_k(approx, EXACT, 1) == 0.0


def test_k_larger_than_exact_list():
    assert recall_at_k(EXACT, EXACT, 10) == 1.0
    assert tie_aware_recall_at_k(EXACT, EXACT, 10) == 1.0


def test_invalid_k():
    with pytest.raises(ValueError):
        recall_at_k(EXACT, EXACT, 0)
    with pytest.raises(ValueError):
        tie_aware_recall_at_k(EXACT, EXACT, 0)


def test_make_queries_size_and_repeatable():
    recipes = {i: (f"r{i}", frozenset(f"i{i}_{j}" for j in range(8))) for i in range(30)}
    q1 = make_queries(recipes, 10, 4, seed=1)
    q2 = make_queries(recipes, 10, 4, seed=1)
    assert q1 == q2
    assert len(q1) == 10 and all(len(q) == 4 for q in q1)


def test_evaluate_identical_queries_found():
    # Querying with a whole recipe: it is always a candidate and always the best match.
    recipes = {i: (f"r{i}", frozenset(f"i{i}_{j}" for j in range(6))) for i in range(20)}
    hasher = MinHasher(128)
    index = build_index(build_signatures(recipes, hasher), 128, 64)
    queries = [recipes[i][1] for i in range(5)]
    exact = exact_results(queries, recipes, 5)
    result = evaluate(queries, exact, recipes, index, hasher, ks=(1, 5))
    assert result["recall"][1] == 1.0
    assert set(result) == {"recall", "strict", "scanned_pct"}
    assert 0 < result["scanned_pct"] <= 100


def test_evaluate_needs_queries():
    with pytest.raises(ValueError):
        evaluate([], [], {}, None, None)
