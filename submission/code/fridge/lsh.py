"""Algorithms 2-3: MinHash signatures and LSH banding.

Strategy: space-and-time tradeoff (hashing). BuildLSH spends time and memory once to
put every recipe into b hash tables. LSHQuery then scores
only the recipes that share a bucket with the fridge in at least one band, instead
of every recipe. Pseudocode: the report, Algorithms 2-3 and the Signature formula.

Signatures are computed with numpy for speed, but they are exactly the Signature formula:
sig[j] = min over the recipe's ingredients of h_j(x). Each band table T_t is stored
as the recipe ids sorted by their band key, so recipes in the same bucket
sit next to each other and a bucket is found with a binary search.
"""
import hashlib

import numpy as np

from .common import TopK, jaccard

NUM_HASHES = 126          # H = b * r (42 bands of 3 rows, chosen with the band sweep)
BANDS = 42                # b
SEED = 310


def ingredient_key(name):
    """A fixed 64-bit number for an ingredient name (the same on every run and machine)."""
    return int.from_bytes(hashlib.blake2b(name.encode("utf-8"), digest_size=8).digest(), "little")


class MinHasher:
    """H hash functions h_j(x) = top 32 bits of (a_j * key(x) + b_j) mod 2^64.

    Multiply-shift hashing: a_j is a random odd 64-bit number, b_j a random 64-bit
    number. uint64 arithmetic in numpy wraps around, which is exactly "mod 2^64".
    """

    def __init__(self, num_hashes=NUM_HASHES, seed=SEED):
        rng = np.random.default_rng(seed)
        self.num_hashes = num_hashes
        self.a = rng.integers(0, 2 ** 63, size=num_hashes, dtype=np.uint64) * np.uint64(2) + np.uint64(1)
        self.b = rng.integers(0, 2 ** 63, size=num_hashes, dtype=np.uint64) * np.uint64(2)

    def hash_matrix(self, names):
        """Row x, column j: h_j(name x). Shape (len(names), H), dtype uint32."""
        keys = np.array([ingredient_key(n) for n in names], dtype=np.uint64)
        with np.errstate(over="ignore"):
            full = keys[:, None] * self.a[None, :] + self.b[None, :]
        return (full >> np.uint64(32)).astype(np.uint32)

    def signature(self, items):
        """Signature for one set: sig[j] = min over x in items of h_j(x)."""
        return self.hash_matrix(sorted(items)).min(axis=0)


def band_keys(signatures, bands, rows):
    """key_t(i) for every recipe i and band t: the band's r numbers combined into one 64-bit key.

    signatures: (n, H) uint32. Returns (n, b) uint64. With r <= 2 the key is exact;
    with more rows two different bands share a key with probability about 2^-64.
    """
    n = signatures.shape[0]
    sig = signatures.astype(np.uint64).reshape(n, bands, rows)
    keys = np.zeros((n, bands), dtype=np.uint64)
    with np.errstate(over="ignore"):
        for j in range(rows):
            if rows <= 2:
                keys = (keys << np.uint64(32)) | sig[:, :, j]
            else:
                keys = keys * np.uint64(0x9E3779B97F4A7C15) + sig[:, :, j] + np.uint64(j + 1)
    return keys


class LSHIndex:
    """BuildLSH (Algorithm 2) in the constructor, LSHQuery (Algorithm 3) in top_k()."""

    def __init__(self, recipes, num_hashes=NUM_HASHES, bands=BANDS, seed=SEED, chunk=20_000):
        if num_hashes % bands:
            raise ValueError(f"bands ({bands}) must divide num_hashes ({num_hashes})")
        self.recipes = recipes
        self.bands, self.rows = bands, num_hashes // bands
        self.hasher = MinHasher(num_hashes, seed)

        # Lines 1-2: a signature for every recipe.
        ids = list(recipes)
        self.ids = np.array(ids, dtype=np.int64)
        vocab = sorted({x for r in recipes.values() for x in r.ingredients})
        index_of = {x: i for i, x in enumerate(vocab)}
        table = self.hasher.hash_matrix(vocab)                 # h_j(x) for every ingredient x
        sigs = np.empty((len(ids), num_hashes), dtype=np.uint32)
        for start in range(0, len(ids), chunk):                # lines 1-2, chunk by chunk
            part = ids[start:start + chunk]
            flat, starts = [], []
            for rid in part:
                starts.append(len(flat))
                flat.extend(index_of[x] for x in recipes[rid].ingredients)
            sigs[start:start + len(part)] = np.minimum.reduceat(table[flat], starts, axis=0)

        # Lines 3-6: one table per band, recipe ids sorted by band key (a bucket = a run of equal keys).
        keys = band_keys(sigs, self.bands, self.rows)          # lines 4-5
        self.tables = []
        for t in range(self.bands):
            order = np.argsort(keys[:, t], kind="stable")      # line 6
            self.tables.append((keys[order, t], self.ids[order]))
        self.indexed = len(ids)                                # line 7: n recipes in b tables

    def candidates(self, fridge):
        """Lines 1-4 of LSHQuery: recipe ids that share a bucket with the fridge in some band."""
        sig = self.hasher.signature(fridge)                                    # line 1
        fkeys = band_keys(sig[None, :], self.bands, self.rows)[0]
        found = []
        for t, (keys, ids) in enumerate(self.tables):                         # line 3
            lo = np.searchsorted(keys, fkeys[t], side="left")                  # line 4: binary search
            hi = np.searchsorted(keys, fkeys[t], side="right")
            if hi > lo:
                found.append(ids[lo:hi])
        if not found:
            return np.empty(0, dtype=np.int64)
        return np.unique(np.concatenate(found))                                # C, no repeats

    def top_k(self, fridge, k=10, with_stats=False):
        """Returns [(recipe_id, score), ...], best first (exact scores, approximate set).

        With with_stats=True, returns (results, number of candidates).
        """
        fridge = frozenset(fridge)
        if not fridge or k <= 0:
            return ([], 0) if with_stats else []
        cands = self.candidates(fridge)                       # lines 1-4
        best = TopK(k)                                        # line 5
        recipes = self.recipes
        for rid in cands.tolist():                            # line 6
            score = jaccard(fridge, recipes[rid].ingredients)  # lines 7-8: exact re-score
            if score > 0.0:
                best.offer(score, rid)                        # line 9
        out = best.best_first()                               # line 10
        return (out, len(cands)) if with_stats else out


def candidate_probability(s, bands, rows):
    """P[a recipe with Jaccard similarity s becomes a candidate] = 1 - (1 - s^r)^b."""
    return 1 - (1 - s ** rows) ** bands
