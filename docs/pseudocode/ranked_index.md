# Ranked index: exact top-k that stops early

Code: `ranked_index.py` (extends Joaquin's `inverted_index.py`). Tests: `test_ranked_index.py`.
Experiment: `experiment_ranked_index.py`. Notation as in [track_a.md](track_a.md).

## The idea

Joaquin's inverted index reads only the posting lists of the fridge items, but it
scores every candidate in them. For a typical fridge that is about 17% of the
database, so the index is only 1.3–2.4× faster than brute force (track_a.md,
"Why the index is faster").

The most_used ranking has a property we can use. Between two recipes with the same
overlap j = |F ∩ R|, the better one is the one with fewer ingredients, then the lower
id, and neither depends on the fridge. So we can number the recipes once in that
order (their **rank**) and keep every posting list sorted by rank. The best recipes
for any fridge are then at the front of the lists, and the search can stop after k.

## Build

```
BUILD-RANKED(R):
    P ← BUILD-INDEX(R)                               ▷ Joaquin's posting lists
    order ← recipe ids sorted by (|Rᵢ|, i)            ▷ rank → id
    for each ingredient x:
        S[x] ← { rank(i) : i ∈ P[x] }                 ▷ hash set: O(1) membership
        L[x] ← S[x] as a sorted list                  ▷ best recipes first
    return order, S, L
```

**Time:** Θ(N log N + N·L): one sort of the recipes plus one sort per posting list.
**Space:** Θ(N·L), the same order as the inverted index (each posting is stored three
times: id list, rank set, rank list).

## Query

```
TOP-K-RANKED(F, k):
    F ← fridge items that appear in some recipe
    found ← []
    for j = |F| down to 1:                           ▷ overlap level
        need ← k − |found|;  if need = 0: break
        level ← []
        for each subset T ⊆ F with |T| = j:
            O ← { S[x] : x ∈ F \ T }                 ▷ items the recipe must NOT use
            if j = 1:                                ▷ T = {x}
                walk L[x] from the front, keep ranks in no set of O,
                stop after need of them               ▷ EARLY STOP
            else:
                E ← (∩_{x∈T} S[x]) \ (∪ O)           ▷ recipes using exactly T
                keep the need smallest ranks of E
            add them to level
        found ← found + the need smallest ranks in level
    return order[r] for r in found
```

## Why it returns the same answer as brute force

1. Every recipe brute force can return has overlap j ≥ 1 with F, and it uses exactly
   one subset T = F ∩ R of the fridge. The query looks at every T, so it sees every
   such recipe at level j = |T|, and only there (the `\ ∪ O` removes recipes that
   also use other fridge items).
2. score_most_used(F, R) = j − ε·(|R| − j). For a fixed j this is decreasing in |R|,
   and brute force breaks equal scores by id: within a level the order is (|R|, id),
   which is exactly rank order. Across levels a higher j always wins because
   ε·|R| < 1.
3. So taking levels from j = |F| down, and within a level the smallest ranks, yields
   brute force's list in brute force's order. `test_ranked_index.py` checks this
   (ids, names and scores) on 500 random fridges and the real 1K sample, and
   `experiment_ranked_index.py` checks it at every database size.

## Time per query

With |F| ≤ 4 there are at most 2^|F| − 1 = 15 subsets.

- Levels j ≥ 2: one set intersection per subset, O(min_{x∈T} |P_x|) each, plus
  O(|E| log k) to keep the best.
- Level j = 1: the walk reads L[x] only until it has `need` recipes that use no
  other fridge item. For a typical fridge most recipes in L[x] qualify, so this is
  close to O(k · |F|) instead of O(|P_x|).

**Worst case:** O(2^|F| · max_x |P_x|), no better than the inverted index, e.g. a
fridge whose items almost always appear together, so the walk has to skip most of
the list. **Typical case:** the j = 1 walk, the step that dominates Joaquin's index
(scoring all ~17% of candidates), becomes O(k), and what remains is the
intersections for pairs and triples, which are much smaller than the posting lists
themselves.

## Results

`python experiment_ranked_index.py` runs all three exact methods through the benchmark setup
from #23 (same nested databases, same 20 fridges of 3–4 items, k = 10, median of 5 repeats on
real data and 3 on synthetic). Full tables: `benchmarks/results/ranked_index_summary.md`.

Real data, time per query (all three measured in the same run):

| Recipes | Brute force | Inverted index | Ranked index | Ranked vs brute | Ranked build |
|---:|---:|---:|---:|---:|---:|
| 1,000 | 0.42 ms | 0.19 ms | 0.071 ms | 6× | 7 ms |
| 10,000 | 7.8 ms | 3.6 ms | 0.096 ms | 81× | 59 ms |
| 100,000 | 64 ms | 32 ms | 0.39 ms | 165× | 1.0 s |
| 200,000 | 102 ms | 64 ms | 0.50 ms | 203× | 2.0 s |
| 1,000,000 (synthetic) | 281 ms | 128 ms | 1.03 ms | 272× | 5.4 s |

- **Same answers:** all three returned identical top-10 lists on all 360 (size, fridge) pairs.
- **Sublinear growth:** the log-log slope of query time is 0.39 on real data (0.46 synthetic),
  against 1.03 for brute force and 1.08 for the plain index. The early stop makes the j = 1
  step cost about k, so what grows with N is only the pair and triple intersections.
- **The price is the build:** 2.0 s at 200K recipes against 0.34 s for the plain index (two
  extra copies of every posting list, plus a sort per list). It pays for itself after about
  20 queries.
- These timings come from a slower laptop than Joaquin's runs in `brute_vs_index_summary.md`
  (brute force 102 ms here vs 35 ms there at 200K), so compare methods within one table, not
  across tables.
