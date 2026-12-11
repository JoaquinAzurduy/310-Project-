"""Recall@k: how good is LSH compared to exact search? (issue #15, B4)

Question answered: "Of the k best recipes found by exact brute force, how many
did LSH also find?"

        recall@k = (LSH results that are among the exact top k) / k

1.0 means LSH found every one of the best k. 0.5 means it found half.

All "results" below are lists of (recipe_id, name, score), best first, which
is the format of nearest_recipes() and lsh_nearest(). Scores must be the
EXACT Jaccard scores (both functions already return those).
"""
import random

from jaccard_brute import nearest_recipes
from lsh import lsh_nearest

EPS = 1e-12  # tolerance for comparing float scores


def _check_k(k):
    if k < 1:
        raise ValueError("k must be at least 1")


def recall_at_k(approx, exact, k):
    """STRICT recall: compare recipe ids.

    Problem: many recipes can have the same score. If 5 recipes tie for 10th
    place, exact search keeps an arbitrary one, and LSH may keep another one
    that is just as good. Strict recall counts that as a miss.
    """
    _check_k(k)
    exact_ids = {r[0] for r in exact[:k]}
    if not exact_ids:
        return 1.0
    approx_ids = {r[0] for r in approx[:k]}
    return len(approx_ids & exact_ids) / len(exact_ids)


def tie_aware_recall_at_k(approx, exact, k):
    """FAIR recall: an LSH result counts as correct if its score is at least
    as high as the exact k-th best score, whichever recipe it is."""
    _check_k(k)
    exact_top = exact[:k]
    if not exact_top:
        return 1.0
    cutoff = exact_top[-1][2]
    hits = sum(1 for r in approx[:k] if r[2] >= cutoff - EPS)
    return min(hits, len(exact_top)) / len(exact_top)


def make_queries(recipes, num_queries, query_size, seed=0):
    """Fridge-style queries: `query_size` random ingredients taken from real recipes."""
    rng = random.Random(seed)
    eligible = [rid for rid, (_name, ings) in recipes.items() if len(ings) >= query_size + 2]
    chosen = rng.sample(eligible, min(num_queries, len(eligible)))
    return [frozenset(rng.sample(sorted(recipes[rid][1]), query_size)) for rid in chosen]


def exact_results(queries, recipes, k):
    """Run exact brute force once per query (the slow part, so do it once)."""
    return [nearest_recipes(q, recipes, k=k) for q in queries]


def evaluate(queries, exact_lists, recipes, index, hasher, ks=(1, 5, 10, 20)):
    """Average recall over all queries, for each k in ks.

    Returns {"recall": {k: value}, "strict": {k: value}, "scanned_pct": value}
    where scanned_pct is the average % of recipes LSH had to look at.
    """
    if not queries:
        raise ValueError("no queries to evaluate")
    max_k = max(ks)
    fair = {k: [] for k in ks}
    strict = {k: [] for k in ks}
    scanned = []
    for q, exact in zip(queries, exact_lists):
        approx = lsh_nearest(q, recipes, index, hasher, k=max_k)
        scanned.append(100 * len(index.candidates(hasher.signature(q))) / len(recipes))
        for k in ks:
            fair[k].append(tie_aware_recall_at_k(approx, exact, k))
            strict[k].append(recall_at_k(approx, exact, k))
    mean = lambda xs: sum(xs) / len(xs)
    return {
        "recall": {k: mean(v) for k, v in fair.items()},
        "strict": {k: mean(v) for k, v in strict.items()},
        "scanned_pct": mean(scanned),
    }
