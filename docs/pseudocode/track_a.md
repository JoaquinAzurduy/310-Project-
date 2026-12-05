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

## Results (#28)

`python experiment_brute_vs_index.py` times both methods on the real data
(1K → 200K recipes) and on synthetic data (1K → 1M, see `synthetic.py`).
Each number is the median of 5 repeats, over the same 20 fridges at every
size. Full tables: `benchmarks/results/brute_vs_index_summary.md`; raw data:
`benchmarks/results/*.csv`.

Real data, time per query:

| Recipes | Brute force | Index | Speedup | Index build |
|---:|---:|---:|---:|---:|
| 1,000 | 0.17 ms | 0.08 ms | 2.2× | 0.8 ms |
| 10,000 | 1.7 ms | 0.8 ms | 2.1× | 6.6 ms |
| 100,000 | 22 ms | 11 ms | 1.9× | 53 ms |
| 200,000 | 35 ms | 27 ms | 1.3× | 98 ms |

**Growth matches the prediction.** Fitting a line to log(time) vs log(N):

| | Measured slope | Predicted |
|---|---:|---:|
| Brute force query | 1.04 (synthetic to 1M: 1.05) | 1 (Θ(N)) |
| Index query | 1.11 (synthetic: 1.05) | 1 (O(N·Σp_f)) |
| Index build | 0.91 (synthetic: 0.91) | 1 (Θ(N·L)) |

Brute force costs about 165–235 ns per recipe at every size, which is what
Θ(N) means in practice.

**The speedup is smaller than the simple prediction.** For our fridges the
index reads posting lists covering Σ p_f = 18.5% of N, which suggests
1 / 0.185 ≈ 5.4× less work. We measure about 2×, for two reasons:

1. Both methods fully score every candidate. About 17% of recipes contain a
   fridge item, and brute force scores exactly the same ones. The index only
   saves the cheap overlap check on the other 83%, so the shared scoring cost
   caps the gain.
2. Brute force reads recipes in memory order; the index jumps to candidate
   recipes in random order. Random access gets more expensive once the data
   no longer fits in the CPU cache, which is why the speedup shrinks to 1.3×
   at 200K and the index slope is a bit above 1.

**The build pays off quickly:** building the index costs about as much as
4–12 brute-force queries, so for any app that answers more than a handful
of queries the index wins.

**Lesson from measuring:** our first runs showed brute force growing faster
than linear (about 200 → 480 ns per recipe). The cause was memory layout,
not the algorithm: the test databases were random picks scattered across the
full dataset, and every recipe kept its own copy of each ingredient name.
Copying each test database compactly and sharing one string per name
(`sys.intern` in `normalize.py`) fixed it.
