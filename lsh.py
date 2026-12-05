"""LSH banding on top of MinHash signatures (issue #14, B3).

Idea: instead of comparing a query against all 180,000 recipes, we only
compare it against a small set of CANDIDATES.

How candidates are found:
  1. Cut each signature (length n) into `bands` pieces of `rows` numbers
     each, so n = bands * rows.
  2. For every band, put the recipe into a bucket labelled by that piece.
  3. Two recipes are CANDIDATES if they land in the same bucket in at
     least one band (all `rows` numbers in that band are equal).

If two sets have Jaccard similarity s, then
     P(candidates) = 1 - (1 - s**rows) ** bands
This is the "S-curve": similar pairs are almost always found, dissimilar
pairs almost never, and `bands` / `rows` decide where the curve bends.
"""
import numpy as np

from jaccard_brute import jaccard
from minhash import DEFAULT_NUM_HASHES, PRIME

# Chosen: 64 bands x 2 rows = 128 hashes (see experiment_lsh_params.py).
# Fridge queries have few ingredients, so true matches have low Jaccard
# similarity and we need a low threshold (about 0.12) to find them.
DEFAULT_BANDS = 64


def candidate_probability(s, bands, rows):
    """Theory: chance that a pair with Jaccard similarity s becomes candidates."""
    return 1 - (1 - s ** rows) ** bands


def threshold(bands, rows):
    """Rough similarity where the S-curve rises from 'unlikely' to 'likely'."""
    return (1 / bands) ** (1 / rows)


def valid_band_choices(num_hashes=DEFAULT_NUM_HASHES):
    """All (bands, rows) pairs with bands * rows == num_hashes."""
    return [(b, num_hashes // b) for b in range(1, num_hashes + 1) if num_hashes % b == 0]


class LSHIndex:
    def __init__(self, num_hashes=DEFAULT_NUM_HASHES, bands=DEFAULT_BANDS):
        if num_hashes % bands != 0:
            raise ValueError(f"bands ({bands}) must divide num_hashes ({num_hashes})")
        self.num_hashes = num_hashes
        self.bands = bands
        self.rows = num_hashes // bands
        # One dictionary per band: bucket label -> list of recipe ids
        self.tables = [{} for _ in range(bands)]

    def _band_keys(self, sig):
        r = self.rows
        # .tobytes() turns the r numbers of a band into one hashable label
        return [sig[i * r:(i + 1) * r].tobytes() for i in range(self.bands)]

    def add(self, item_id, sig):
        if (sig == PRIME).all():
            return  # empty set: skip, otherwise all empty sets share one bucket
        for table, key in zip(self.tables, self._band_keys(sig)):
            table.setdefault(key, []).append(item_id)

    def candidates(self, sig):
        """Ids that share at least one bucket with this signature."""
        found = set()
        for table, key in zip(self.tables, self._band_keys(sig)):
            found.update(table.get(key, ()))
        return found


def build_index(signatures, num_hashes=DEFAULT_NUM_HASHES, bands=DEFAULT_BANDS):
    """signatures: {recipe_id: signature}  ->  LSHIndex"""
    index = LSHIndex(num_hashes, bands)
    for rid, sig in signatures.items():
        index.add(rid, sig)
    return index


def lsh_nearest(query, recipes, index, hasher, k=10):
    """Approximate top-k: only candidates are scored, using the EXACT Jaccard.

    Same output format as nearest_recipes() in jaccard_brute.py:
    [(recipe_id, name, score), ...] best first.
    """
    query = frozenset(query)
    cands = index.candidates(hasher.signature(query))
    scored = [(rid, recipes[rid][0], jaccard(query, recipes[rid][1])) for rid in cands]
    scored.sort(key=lambda t: t[2], reverse=True)
    return scored[:k]
