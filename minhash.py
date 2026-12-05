"""MinHash signatures for ingredient sets (issue #13, B2).

Idea: a MinHash signature is a short list of numbers that summarizes a set.
If two sets have Jaccard similarity J, then each position of their two
signatures matches with probability exactly J. So the fraction of matching
positions is an ESTIMATE of J, and we never have to compare the full sets.
"""
import hashlib
from functools import lru_cache

import numpy as np

# 2**31 - 1 is a prime. Keeping it this small means (a * x + b) always fits
# inside a 64-bit integer, so numpy can do all the math without overflow.
PRIME = 2**31 - 1

# Our choice for the number of hash functions (see experiment_minhash_error.py
# for the evidence behind it).
DEFAULT_NUM_HASHES = 128


@lru_cache(maxsize=None)
def token_hash(token):
    """Turn an ingredient string into a number between 0 and PRIME - 1.

    We use md5 instead of Python's built-in hash() because hash() gives a
    DIFFERENT answer every time you start Python, which would make results
    impossible to repeat.
    """
    digest = hashlib.md5(token.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % PRIME


class MinHasher:
    """A family of `num_hashes` random hash functions h(x) = (a*x + b) % PRIME."""

    def __init__(self, num_hashes=DEFAULT_NUM_HASHES, seed=42):
        self.num_hashes = num_hashes
        rng = np.random.default_rng(seed)
        self.a = rng.integers(1, PRIME, size=num_hashes, dtype=np.int64)
        self.b = rng.integers(0, PRIME, size=num_hashes, dtype=np.int64)

    def signature(self, items):
        """Return the MinHash signature (length = num_hashes) of a set of strings."""
        if len(items) == 0:
            # Empty set: fill with PRIME, a value no real hash can ever equal.
            return np.full(self.num_hashes, PRIME, dtype=np.int32)
        x = np.array([token_hash(t) for t in items], dtype=np.int64)
        # Rows = hash functions, columns = ingredients.
        hashed = (self.a[:, None] * x[None, :] + self.b[:, None]) % PRIME
        # For each hash function keep the SMALLEST value ("min" hash).
        return hashed.min(axis=1).astype(np.int32)


def estimate_jaccard(sig_a, sig_b):
    """Estimate Jaccard similarity = fraction of signature positions that match."""
    if len(sig_a) != len(sig_b):
        raise ValueError("Signatures must have the same length")
    if (sig_a == PRIME).all() and (sig_b == PRIME).all():
        return 0.0  # both sets empty; matches jaccard() in jaccard_brute.py
    return float(np.mean(sig_a == sig_b))


def build_signatures(recipes, hasher):
    """recipes: {id: (name, ingredient_set)}  ->  {id: signature}"""
    return {rid: hasher.signature(ings) for rid, (_name, ings) in recipes.items()}


def expected_error(j, num_hashes):
    """Theory: standard error of the estimate = sqrt(J * (1 - J) / n)."""
    return (j * (1 - j) / num_hashes) ** 0.5