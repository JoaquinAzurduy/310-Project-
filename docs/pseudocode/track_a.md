# Track A: exact matching (Joaquin)

Code: `normalize.py`, `data_loader.py`, `scoring.py`, `brute_force.py`, `inverted_index.py`.
Tests: `test_normalize.py`, `test_data_loader.py`, `test_scoring.py`, `test_matching.py`.

## Notation

| Symbol | Meaning |
|---|---|
| R = {R₁ … R_N} | recipe database; each Rᵢ is a set of ingredients |
| N | number of recipes (1K → 200K in our experiments) |
| L | average number of ingredients per recipe (`python data_loader.py` prints it) |
| F | the fridge: 3–4 ingredients |
| k | number of results to return |
| P_f | posting list of ingredient f: the ids of the recipes that contain f |
| C | number of candidates: recipes that contain at least one fridge item |

## What counts as a match

A recipe Rᵢ is a match only if it uses at least one fridge item: F ∩ Rᵢ ≠ ∅.
Without this rule "fewest missing" would rank tiny recipes (for example
water + sugar) at the top even though they use nothing from the fridge.

## Scoring: three definitions of "best" (higher is better)

With used = |F ∩ R| and missing = R \ F:

| Rule | Score | Cost per recipe |
|---|---|---|
| most_used | used − ε·\|missing\| | O(\|F\|) |
| fewest_missing | −\|missing\| + ε·used | O(\|F\|) |
| weighted | −Σ_{x ∈ missing} w(x) + ε·used, where w(x) = 0.2 for a pantry basic (salt, oil, flour…) and 1 otherwise | O(\|R\|) |

ε = 0.001 only breaks ties (it is smaller than any difference in the main
term). |missing| is computed as |R| − used, so the first two rules cost
O(|F|) per recipe: set intersection walks the smaller set.

## A5: Brute force

```
TOP-K-BRUTE(F, R, k, score):
    H ← empty min-heap holding at most k (score, id) pairs
    for each recipe Rᵢ in R:                        ▷ N iterations
        if F ∩ Rᵢ = ∅: continue                     ▷ O(|F|)
        s ← score(F, Rᵢ)                            ▷ O(L) at most
        push (s, i) onto H
        if |H| > k: pop the smallest from H         ▷ O(log k)
    return the pairs in H, best first (ties: smaller id first)
```

**Time:** Θ(N·|F|) for the overlap checks plus O(C·(L + log k)) to score and
rank the matches. The fridge has at most 4 items, so this is **Θ(N)**: every
query reads every recipe, however few of them are relevant.
**Extra space:** O(k).

## A6: Inverted index

```
BUILD-INDEX(R):
    P ← empty map from ingredient to list of recipe ids
    for each recipe Rᵢ in R:
        for each ingredient x in Rᵢ:
            append i to P[x]
    return P
```

**Time and space:** Θ(Σ|Rᵢ|) = Θ(N·L), paid once and reused by every query.

```
TOP-K-INDEX(F, P, R, k, score):
    C ← ∅
    for each item f in F:
        C ← C ∪ P[f]                                ▷ |P_f| steps
    H ← empty min-heap holding at most k (score, id) pairs
    for each id i in C:
        s ← score(F, Rᵢ)
        push (s, i) onto H
        if |H| > k: pop the smallest from H
    return the pairs in H, best first (ties: smaller id first)
```

**Time:** O(Σ_{f∈F} |P_f| + C·(L + log k)), with C ≤ Σ_{f∈F} |P_f|. Recipes
that share nothing with the fridge are never touched.

## Why the index returns the same answer

i ∈ C ⇔ i ∈ P_f for some f ∈ F ⇔ f ∈ Rᵢ for some f ∈ F ⇔ F ∩ Rᵢ ≠ ∅.
So C is exactly the set of recipes brute force keeps. Both score them with
the same function and break ties the same way, so the two return identical
lists. `test_matching.py` checks this on 600 random queries (200 per scoring
rule) over a synthetic database.

## Why the index is faster

Brute force reads all N recipes on every query. The index reads only the
posting lists of the fridge items. If ingredient f appears in a fraction p_f
of all recipes, then |P_f| = p_f·N, so the index does work proportional to

  N · Σ_{f∈F} p_f   instead of   N.

**Prediction for the runtime experiment (#28):** both methods are still
linear in N, because posting lists grow with the database. On a log-log plot
both lines should have slope ≈ 1, with the index line lower by a factor of
about 1 / Σ p_f. For a fridge of ordinary ingredients that each appear in a
few percent of recipes, that is a large constant-factor win.
`python data_loader.py` prints p_f for the most common ingredients.

**Worst case:** a fridge of very common items (salt, butter, sugar…) has
Σ p_f close to 1. Then C ≈ N and the index does no better than brute force,
slightly worse because it also builds the candidate set. Both are O(N) in the
worst case. The index wins on typical queries, at the cost of Θ(N·L) memory
and a one-time Θ(N·L) build.
