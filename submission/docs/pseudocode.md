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

---

## Algorithm 1: BruteForceTopK (design strategy: brute force / exhaustive search)

```
BruteForceTopK(F, R, k)
 1  H ← empty min-heap of (score, id) pairs, worst pair on top      ▷ holds at most k pairs
 2  for i ← 1 to n do
 3      c ← 0
 4      for each x in F do                                           ▷ f iterations
 5          if x ∈ I_i then c ← c + 1                                 ▷ BASIC OPERATION (hash-set lookup)
 6      if c = 0 then continue                                       ▷ shares nothing with the fridge
 7      J ← c / (f + m_i − c)
 8      if |H| < k then push (J, i) onto H
 9      else if (J, i) is better than the top of H then replace the top of H with (J, i)
10  return the pairs in H, best first
```

- **Idea.** Score every recipe exactly and keep the k best seen so far.
- **Correctness.** Every recipe is scored exactly once, and the heap always holds the k best scored
  so far. So the final heap is the exact top k.

## Algorithm 2: Signature (MinHash)

```
Signature(S, h_1, ..., h_H)
 1  for j ← 1 to H do
 2      sig[j] ← min over x in S of h_j(x)                          ▷ |S| hash evaluations
 3  return sig
```

- **The hash functions.** h_j(x) = top 32 bits of (a_j · key(x) + b_j) mod 2^64. Here key(x) is a fixed
  64-bit hash of the ingredient name, a_j is a random odd 64-bit number and b_j is a random 64-bit number
  (multiply-shift hashing).
- **Key fact (Broder 1997).** For a random hash function, P[min h(A) = min h(B)] = J(A, B). So matching
  positions of two signatures estimate their Jaccard similarity.

## Algorithm 3: BuildLSH (design strategy: space-and-time tradeoff / hashing; done once)

```
BuildLSH(R, H, b, r)                                                ▷ H = b · r hash functions
 1  for i ← 1 to n do
 2      sig_i ← Signature(I_i)                                      ▷ H · m_i hash evaluations
 3  for t ← 1 to b do                                               ▷ one table per band
 4      for i ← 1 to n do
 5          key_t(i) ← hash of the band sig_i[(t−1)r + 1 .. t·r]
 6      T_t ← recipe ids sorted by key_t                            ▷ equal keys are adjacent: one bucket
 7  return T_1, ..., T_b
```

## Algorithm 4: LSHQuery

```
LSHQuery(F, T_1..T_b, k)
 1  sig_F ← Signature(F)
 2  C ← ∅                                                           ▷ candidate recipes
 3  for t ← 1 to b do
 4      C ← C ∪ (bucket of T_t whose key equals key_t(sig_F))       ▷ binary search in T_t
 5  H ← empty min-heap of (score, id) pairs
 6  for each i in C do
 7      c ← |F ∩ I_i|                                                ▷ f lookups, as in Algorithm 1
 8      J ← c / (f + m_i − c)                                       ▷ exact re-score
 9      keep (J, i) in H if it is among the k best (lines 8–9 of Algorithm 1)
10  return the pairs in H, best first
```

- **Idea.** Pay once, up front, to put every recipe into b hash tables. Then a query only scores the
  recipes that land in the same bucket as the fridge in at least one band.
- **Candidate probability.** A recipe with similarity s becomes a candidate with probability
  1 − (1 − s^r)^b (the S-curve).
- **Correctness.** Every returned score is exact, but a good recipe can be missed if it is never a
  candidate. That is the price of the speedup, and recall@k measures it.

---

## Cost functions (derivations go in the report; summary here)

Notation:
- n = recipes in the collection (input size).
- f = |F|, the number of fridge items.
- m̄ = average ingredients per recipe.
- H = b · r, the number of hash functions.
- C = |C|, the number of candidates.

**Algorithm 1.**
- Basic operation: the set lookup in line 5.
- Every case: C(n) = Σ_{i=1}^{n} f = n · f lookups.
- Worst case: the heap updates add Σ_{i=1}^{n} log k.
- Total: T(n) = Θ(n · (f + log k)) = Θ(n) for a fixed fridge size and k.

**Algorithm 3 (build, once).**
- Basic operation: a hash evaluation h_j(x).
- T(n) = Σ_{i=1}^{n} H · m_i + b · n log n = Θ(H · n · m̄ + b · n log n).

**Algorithm 4 (query).**
- Signature: H · f hash evaluations.
- Bucket lookups: b binary searches, Θ(b log n).
- Re-scoring: C · f set lookups, plus the heap.
- T = Θ(H f + b log n + C (f + log k)).
- Expected number of candidates: E[C] = Σ_{i=1}^{n} (1 − (1 − s_i^r)^b), where s_i = J(F, I_i).
  - Recipes that share nothing with F have s_i = 0 and are never candidates.
  - So E[C] grows linearly with n, but with a small constant (the average candidate probability).
- Worst case: C = n, every recipe is a candidate. Then T = Θ(n), no better than brute force.
- Best case: C = 0. Then T = Θ(H f + b log n).
