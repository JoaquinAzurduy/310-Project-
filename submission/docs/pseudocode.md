# Pseudocode

Both algorithms solve the same problem and return the same kind of answer.

**Input.**
- A fridge F: a set of f ingredient names (normalized; usually f = 3 or 4).
- A recipe collection R = r_1, ..., r_n. Each recipe r_i has an ingredient set I_i of size m_i.
  In this project R is `code/recipes_rated_3_5.csv`: the 215,240 Food.com recipes rated 3.5 stars
  or higher. The rating filter is applied once, when that file is made, so the algorithms don't need it.
- A number k of results to return.

**Output.** Up to k recipes that share at least one ingredient with F, ordered by Jaccard similarity

    J(F, I_i) = |F ∩ I_i| / |F ∪ I_i| = c / (f + m_i − c),   where c = |F ∩ I_i|,

highest first. Ties go to the smaller recipe id, so every run returns the same list.

The line numbers below are referenced in the code (`# line N`), the report and the slides.
Only n grows. LSH uses 126 hash functions split into 42 bands of 3 rows; these are constants
chosen once, so they are written as numbers.

---

## Algorithm 1: BruteForceTopK (design strategy: brute force / exhaustive search)

```
BruteForceTopK(F, R, k)
 1  heap ← empty min-heap
 2  for i ← 1 to n do
 3      c ← 0
 4      for each x in F do
 5          if x ∈ I_i then c ← c + 1
 6      if c = 0 then skip
 7      J ← c / (f + m_i − c)
 8      if |heap| < k then push (J, i) onto heap
 9      else if (J, i) beats the top then replace it
10  return heap, best first
```

- **The heap.** A min-heap of at most k (J, i) pairs, worst pair on top. A pair beats the top if its
  score is higher, or equal with a smaller id.
- **Idea.** Score every recipe exactly and keep the k best seen so far.
- **Correctness.** Every recipe is scored exactly once, and the heap always holds the k best scored
  so far. So the final heap is the exact top k.

## MinHash signature

For 126 fixed random hash functions, the signature of a set S is

    Signature(S) = (min over x in S of h_1(x), ..., min over x in S of h_126(x)): 126 numbers.

- **The hash functions.** h_j(x) = top 32 bits of (a_j · key(x) + b_j) mod 2^64. Here key(x) is a fixed
  64-bit hash of the ingredient name, a_j is a random odd 64-bit number and b_j is a random 64-bit number
  (multiply-shift hashing).
- **Key fact (Broder 1997).** For a random hash function, P[min h(A) = min h(B)] = J(A, B). So matching
  positions of two signatures estimate their Jaccard similarity.

## Algorithm 2: BuildLSH (design strategy: space-and-time tradeoff / hashing; run once)

```
BuildLSH(R)
 1  for i ← 1 to n do
 2      sig_i ← Signature(I_i)
 3  for t ← 1 to 42 do
 4      for i ← 1 to n do
 5          key_t[i] ← hash(band t of sig_i)
 6      T_t ← recipe ids sorted by key_t
 7  return T_1, ..., T_42
```

- Band t of a signature is its 3 values 3t − 2, 3t − 1 and 3t.
- Sorting puts recipes with equal keys next to each other; that run is one bucket.

## Algorithm 3: LSHQuery

```
LSHQuery(F, T_1, ..., T_42, k)
 1  sig ← Signature(F)
 2  cand ← ∅
 3  for t ← 1 to 42 do
 4      cand ← cand ∪ bucket(T_t, sig)
 5  heap ← empty min-heap
 6  for each i in cand do
 7      c ← |F ∩ I_i|
 8      J ← c / (f + m_i − c)
 9      keep (J, i) if among the k best
10  return heap, best first
```

- **bucket(T_t, sig).** The run of recipes in T_t whose key equals the hash of band t of sig, found by
  binary search.
- **Line 9.** The same heap step as lines 8–9 of Algorithm 1.
- **Idea.** Pay once, up front, to put every recipe into 42 sorted tables. Then a search only scores the
  recipes that share at least one band with the fridge.
- **Candidate probability.** A recipe with similarity s becomes a candidate with probability
  1 − (1 − s^3)^42: 94% at s = 0.4 but only 4% at s = 0.1.
- **Correctness.** Every returned score is exact, but a good recipe can be missed if it is never a
  candidate. That is the price of the speedup.

---

## Cost functions (derivations are in the report; summary here)

Notation:
- n = number of recipes (the input size).
- f = |F|, the number of fridge items.
- k = number of recipes returned.
- m̄ = average ingredients per recipe.
- |cand| = number of candidates in one search.

**Algorithm 1.**
- Basic operation: the hash-set lookup on line 5.
- Every case: C(n) = Σ_{i=1}^{n} f = n · f lookups.
- Worst case: the heap updates add Σ_{i=1}^{n} log k.
- Total: T(n) = Θ(n · (f + log k)) = Θ(n) for a fixed fridge size and k.
- Space: Θ(k) for the heap; no preprocessing.

**Algorithm 2 (build, once).**
- Lines 1–2: Σ_{i=1}^{n} 126 · m_i = 126 · n · m̄ hash evaluations.
- Lines 3–6: 42 sorts of n ids, 42 · n log n.
- P(n) = Θ(126 · n · m̄ + 42 · n log n) = Θ(n log n).
- Space: Θ(42 · n) = Θ(n), about 145 MB.

**Algorithm 3 (search).**
- Line 1: 126 · f hash evaluations.
- Lines 3–4: 42 binary searches, Θ(42 log n).
- Lines 6–9: |cand| · f set lookups, plus the heap.
- T = Θ(126 f + 42 log n + |cand| (f + log k)).
- Expected number of candidates: E[|cand|] = Σ_{i=1}^{n} (1 − (1 − s_i^3)^42), where s_i = J(F, I_i).
  - Recipes that share nothing with F have s_i = 0 and are never candidates.
  - So E[|cand|] grows linearly with n, but with a small constant: on average 831 of 215,240 (0.4%).
- Worst case: |cand| = n, every recipe is a candidate. Then T = Θ(n), no better than brute force.
- Best case: |cand| = 0. Then T = Θ(126 f + 42 log n).
