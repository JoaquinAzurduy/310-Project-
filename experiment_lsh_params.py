"""Experiment for issue #14: how many bands and rows?

Run:  python experiment_lsh_params.py
Prints tables and saves a chart to results/lsh_scurves.png

Part 1: theory table (S-curve) for every way to split 128 hashes.
Part 2: check the theory with made-up sets of known similarity.
Part 3: real recipes: how much of the data does each setting scan, and how
        many of the exact top-10 recipes does it still find? (A quick
        preview of Recall@k; issue #15 does this metric properly.)
"""
import os
import random

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from jaccard_brute import jaccard, nearest_recipes
from lsh import (LSHIndex, build_index, candidate_probability, threshold,
                 valid_band_choices)
from minhash import DEFAULT_NUM_HASHES, MinHasher, build_signatures

NUM_HASHES = DEFAULT_NUM_HASHES
PLOT_SETTINGS = [(64, 2), (32, 4), (16, 8), (8, 16)]   # (bands, rows)
TRIALS = 200
SAMPLE_SIZE = 30_000       # recipes used in Part 3 (keeps memory small)
NUM_QUERIES = 50
QUERY_SIZE = 4             # "3-4 ingredients in your fridge"
K = 10


def make_pair(j, union_size=20):
    inter = round(j * union_size)
    rest = union_size - inter
    half = rest // 2
    common = {f"c{i}" for i in range(inter)}
    return (common | {f"a{i}" for i in range(half)},
            common | {f"b{i}" for i in range(rest - half)})


def part1_theory():
    print("PART 1: theory. Chance that a pair becomes candidates")
    print(f"{'bands':>6} {'rows':>5} {'threshold':>10} {'J=0.2':>7} {'J=0.3':>7} {'J=0.5':>7} {'J=0.75':>7}")
    for b, r in valid_band_choices(NUM_HASHES):
        ps = [candidate_probability(s, b, r) for s in (0.2, 0.3, 0.5, 0.75)]
        print(f"{b:>6} {r:>5} {threshold(b, r):>10.2f} " + " ".join(f"{p:>7.3f}" for p in ps))


def part2_empirical():
    """Fraction of trials where a pair with true similarity j became candidates."""
    js = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
    hits = {(s, j): 0 for s in PLOT_SETTINGS for j in js}
    for j in js:
        a, b = make_pair(j)
        for seed in range(TRIALS):
            h = MinHasher(NUM_HASHES, seed=seed)
            sa, sb = h.signature(a), h.signature(b)
            for bands, rows in PLOT_SETTINGS:
                idx = LSHIndex(NUM_HASHES, bands)
                idx.add("a", sa)
                hits[((bands, rows), j)] += "a" in idx.candidates(sb)
    return js, {k: v / TRIALS for k, v in hits.items()}


def save_chart(js, observed):
    os.makedirs("results", exist_ok=True)
    plt.figure(figsize=(7.5, 4.8))
    xs = np.linspace(0, 1, 200)
    for i, (b, r) in enumerate(PLOT_SETTINGS):
        color = f"C{i}"
        plt.plot(xs, candidate_probability(xs, b, r), color=color, label=f"theory {b} bands x {r} rows")
        plt.plot(js, [observed[((b, r), j)] for j in js], "o", color=color, markersize=4)
    plt.xlabel("true Jaccard similarity of the pair")
    plt.ylabel("probability the pair becomes candidates")
    plt.title("LSH S-curves (lines = theory, dots = experiment)")
    plt.legend(fontsize=8)
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig("results/lsh_scurves.png", dpi=150)
    print("\nSaved chart to results/lsh_scurves.png")


def part3_real_data():
    from jaccard_brute import load_recipes
    all_recipes = load_recipes()
    rng = random.Random(0)
    ids = rng.sample(list(all_recipes), min(SAMPLE_SIZE, len(all_recipes)))
    recipes = {rid: all_recipes[rid] for rid in ids}

    hasher = MinHasher(NUM_HASHES)
    sigs = build_signatures(recipes, hasher)

    # Fridge-style queries: 4 random ingredients taken from a real recipe
    queries = []
    big = [rid for rid in ids if len(recipes[rid][1]) >= QUERY_SIZE + 2]
    for rid in rng.sample(big, min(NUM_QUERIES, len(big))):
        queries.append(frozenset(rng.sample(sorted(recipes[rid][1]), QUERY_SIZE)))

    exact = [{r[0] for r in nearest_recipes(q, recipes, k=K)} for q in queries]

    print(f"\nPART 3: real recipes ({len(recipes)} recipes, {len(queries)} queries of {QUERY_SIZE} ingredients)")
    print(f"{'bands':>6} {'rows':>5} {'threshold':>10} {'% data scanned':>15} {f'recall@{K}':>10}")
    for bands, rows in [(64, 2), (32, 4), (16, 8)]:
        index = build_index(sigs, NUM_HASHES, bands)
        scanned, recall = [], []
        for q, truth in zip(queries, exact):
            cands = index.candidates(hasher.signature(q))
            scanned.append(100 * len(cands) / len(recipes))
            scored = sorted(((jaccard(q, recipes[c][1]), c) for c in cands), reverse=True)[:K]
            recall.append(len(truth & {c for _, c in scored}) / K)
        print(f"{bands:>6} {rows:>5} {threshold(bands, rows):>10.2f} {np.mean(scanned):>14.1f}% {np.mean(recall):>10.2f}")
        del index
    print("\n(Ties in Jaccard score can make recall look a little lower than it really is.)")


if __name__ == "__main__":
    part1_theory()
    js, observed = part2_empirical()
    save_chart(js, observed)
    try:
        part3_real_data()
    except FileNotFoundError:
        print("\n(Skipped real-data part: data/RAW_recipes.csv not found)")
