"""Experiment for issue #13: how many hash functions, and how big is the error?

Run:  python experiment_minhash_error.py
Prints a table and saves a chart to results/minhash_error.png
"""
import itertools
import os
import random

import matplotlib
matplotlib.use("Agg")  # draw to a file, no window needed
import matplotlib.pyplot as plt
import numpy as np

from jaccard_brute import jaccard
from minhash import MinHasher, estimate_jaccard, expected_error

HASH_COUNTS = [16, 32, 64, 128, 256, 512]
TRUE_JACCARDS = [0.1, 0.3, 0.5, 0.7, 0.9]
UNION_SIZE = 20
TRIALS = 300
NUM_RECIPES_IN_DATASET = 180_000  # used only for the memory estimate


def make_pair(j, union_size=UNION_SIZE):
    """Build two sets whose true Jaccard similarity is exactly j."""
    inter = round(j * union_size)
    rest = union_size - inter
    half = rest // 2
    common = {f"c{i}" for i in range(inter)}
    a = common | {f"a{i}" for i in range(half)}
    b = common | {f"b{i}" for i in range(rest - half)}
    assert abs(jaccard(a, b) - j) < 1e-9
    return a, b


def synthetic_experiment():
    """For each (n, J): repeat many times with different random hash functions."""
    rms = {}  # (n, j) -> observed root-mean-square error
    for n in HASH_COUNTS:
        for j in TRUE_JACCARDS:
            a, b = make_pair(j)
            errors = []
            for trial in range(TRIALS):
                h = MinHasher(n, seed=trial)
                errors.append(estimate_jaccard(h.signature(a), h.signature(b)) - j)
            rms[(n, j)] = float(np.sqrt(np.mean(np.square(errors))))
    return rms


def print_table(rms):
    print("\nWorst case is J = 0.5 (that is where the error is biggest).")
    print(f"{'hashes':>7} {'theory':>8} {'observed':>9} {'memory (MB)':>12}")
    for n in HASH_COUNTS:
        mem = NUM_RECIPES_IN_DATASET * n * 4 / 1e6  # 4 bytes per number
        print(f"{n:>7} {expected_error(0.5, n):>8.4f} {rms[(n, 0.5)]:>9.4f} {mem:>12.0f}")


def save_chart(rms):
    os.makedirs("results", exist_ok=True)
    plt.figure(figsize=(7, 4.5))
    for j in TRUE_JACCARDS:
        plt.plot(HASH_COUNTS, [rms[(n, j)] for n in HASH_COUNTS], marker="o", label=f"observed, J={j}")
    plt.plot(HASH_COUNTS, [expected_error(0.5, n) for n in HASH_COUNTS],
             "k--", label="theory, J=0.5: sqrt(J(1-J)/n)")
    plt.xscale("log", base=2)
    plt.xticks(HASH_COUNTS, [str(n) for n in HASH_COUNTS])
    plt.xlabel("number of hash functions (n)")
    plt.ylabel("typical error of the estimate (RMS)")
    plt.title("MinHash estimation error shrinks like 1 / sqrt(n)")
    plt.legend(fontsize=8)
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig("results/minhash_error.png", dpi=150)
    print("\nSaved chart to results/minhash_error.png")


def real_data_check(num_recipes=300, seed=0):
    """Same test on real recipes: estimated vs exact Jaccard for many pairs."""
    from jaccard_brute import load_recipes
    recipes = load_recipes()
    ids = random.Random(seed).sample(list(recipes), num_recipes)
    pairs = []
    for x, y in itertools.combinations(ids, 2):
        j = jaccard(recipes[x][1], recipes[y][1])
        if j > 0:
            pairs.append((x, y, j))
    print(f"\nReal data: {len(pairs)} recipe pairs with J > 0")
    print(f"{'hashes':>7} {'mean abs error':>15}")
    for n in HASH_COUNTS:
        h = MinHasher(n)
        sigs = {rid: h.signature(recipes[rid][1]) for rid in ids}
        err = [abs(estimate_jaccard(sigs[x], sigs[y]) - j) for x, y, j in pairs]
        print(f"{n:>7} {np.mean(err):>15.4f}")


if __name__ == "__main__":
    rms = synthetic_experiment()
    print_table(rms)
    save_chart(rms)
    try:
        real_data_check()
    except FileNotFoundError:
        print("\n(Skipped real-data check: data/RAW_recipes.csv not found)")