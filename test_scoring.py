import pytest

from scoring import (BASIC_COST, OTHER_COST, SCORERS, best_k, matches,
                     missing_cost, score_fewest_missing, score_most_used,
                     score_weighted)

FRIDGE = frozenset({"chicken", "rice", "broccoli"})


def test_scorers_registry():
    assert set(SCORERS) == {"most_used", "fewest_missing", "weighted"}


def test_matches_needs_one_fridge_item():
    assert matches(FRIDGE, frozenset({"chicken", "soy sauce"}))
    assert not matches(FRIDGE, frozenset({"sugar", "water"}))


def test_most_used_vs_fewest_missing_disagree():
    big = frozenset({"chicken", "rice", "broccoli", "soy sauce", "ginger", "sesame oil"})
    small = frozenset({"chicken", "rice"})
    # big uses all 3 fridge items; small uses 2 but needs nothing else
    assert score_most_used(FRIDGE, big) > score_most_used(FRIDGE, small)
    assert score_fewest_missing(FRIDGE, small) > score_fewest_missing(FRIDGE, big)


def test_most_used_tie_goes_to_fewer_missing():
    exact = frozenset({"chicken", "rice", "broccoli"})
    extra = exact | {"cream"}
    assert round(score_most_used(FRIDGE, exact)) == round(score_most_used(FRIDGE, extra)) == 3
    assert score_most_used(FRIDGE, exact) > score_most_used(FRIDGE, extra)


def test_fewest_missing_tie_goes_to_more_used():
    uses_two = frozenset({"chicken", "rice", "soy sauce"})
    uses_one = frozenset({"chicken", "soy sauce"})
    assert score_fewest_missing(FRIDGE, uses_two) > score_fewest_missing(FRIDGE, uses_one)


def test_weighted_missing_salt_costs_less_than_missing_chicken():
    fridge = frozenset({"rice", "broccoli"})
    needs_salt = frozenset({"rice", "broccoli", "salt"})
    needs_chicken = frozenset({"rice", "broccoli", "chicken"})
    assert score_weighted(fridge, needs_salt) > score_weighted(fridge, needs_chicken)
    # plain fewest_missing sees both as "1 missing"
    assert score_fewest_missing(fridge, needs_salt) == score_fewest_missing(fridge, needs_chicken)


def test_weighted_three_basics_beat_one_main_ingredient():
    fridge = frozenset({"egg"})
    needs_basics = frozenset({"egg", "salt", "butter", "flour"})
    needs_ham = frozenset({"egg", "ham"})
    assert score_weighted(fridge, needs_basics) > score_weighted(fridge, needs_ham)


def test_missing_cost():
    assert missing_cost(FRIDGE, frozenset({"rice", "salt", "beef"})) == pytest.approx(BASIC_COST + OTHER_COST)
    assert missing_cost(FRIDGE, FRIDGE) == 0


def test_best_k_orders_by_score_then_id():
    scored = [(1.0, 5, "e"), (2.0, 3, "c"), (1.0, 2, "b"), (0.5, 1, "a")]
    assert best_k(scored, 3) == [(3, "c", 2.0), (2, "b", 1.0), (5, "e", 1.0)]


def test_best_k_edge_cases():
    scored = [(1.0, 1, "a"), (2.0, 2, "b")]
    assert best_k(scored, 10) == [(2, "b", 2.0), (1, "a", 1.0)]
    assert best_k(scored, 0) == []
    assert best_k([], 5) == []
