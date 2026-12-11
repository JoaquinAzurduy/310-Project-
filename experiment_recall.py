"""Experiment for issue #15: Recall@k of LSH vs exact search.

Run:   python experiment_recall.py            (30,000 recipes, quick)
       python experiment_recall.py 180000     (all recipes, slow, needs lots of memory)

For 3-ingredient and 4-ingredient "fridge" queries it prints, for each LSH
setting: how much of the data is scanned and the recall@k for several k.
Saves a chart to results/recall_vs_k.png
"""
import os
import random
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from jaccard_brute import load_recipes
from lsh import build_index, threshold
from minhash import DEFAULT_NUM_HASHES, MinHasher, build_signatures
from recall import evaluate, exact_results, make_queries

NUM_HASHES = DEFAULT_NUM_HASHES
SETTINGS = [(64, 2), (32, 4), (16, 8)]   # (bands, rows)
QUERY_SIZES = [3, 4]
NUM_QUERIES = 100
KS = [1, 5, 10, 20]


def main(sample_size):
    all_recipes = load_recipes()
    ids = random.Random(0).sample(list(all_recipes), min(sample_size, len(all_recipes)))
    recipes = {rid: all_recipes[rid] for rid in ids}
    print(f"Using {len(recipes)} recipes, {NUM_QUERIES} queries per query size.")

    hasher = MinHasher(NUM_HASHES)
    sigs = build_signatures(recipes, hasher)

    # Exact brute force is the slow part: run it once per query and reuse it.
    queries = {size: make_queries(recipes, NUM_QUERIES, size) for size in QUERY_SIZES}
    exact = {size: exact_results(queries[size], recipes, max(KS)) for size in QUERY_SIZES}

    results = {}   # (size, bands, rows) -> evaluate() output
    for bands, rows in SETTINGS:
        index = build_index(sigs, NUM_HASHES, bands)
        for size in QUERY_SIZES:
            results[(size, bands, rows)] = evaluate(queries[size], exact[size], recipes, index, hasher, KS)
        del index

    for size in QUERY_SIZES:
        print(f"\nQueries with {size} ingredients")
        head = "".join(f"{f'recall@{k}':>11}" for k in KS)
        print(f"{'bands':>6} {'rows':>5} {'threshold':>10} {'% scanned':>10}{head} {'strict@10':>10}")
        for bands, rows in SETTINGS:
            r = results[(size, bands, rows)]
            row = "".join(f"{r['recall'][k]:>11.2f}" for k in KS)
            print(f"{bands:>6} {rows:>5} {threshold(bands, rows):>10.2f} {r['scanned_pct']:>9.1f}%{row} {r['strict'][10]:>10.2f}")
    print("\nrecall counts ties fairly; strict@10 compares recipe ids only (see recall.py).")

    os.makedirs("results", exist_ok=True)
    fig, axes = plt.subplots(1, len(QUERY_SIZES), figsize=(10, 4), sharey=True)
    for ax, size in zip(axes, QUERY_SIZES):
        for bands, rows in SETTINGS:
            r = results[(size, bands, rows)]
            ax.plot(KS, [r["recall"][k] for k in KS], marker="o",
                    label=f"{bands}x{rows} ({r['scanned_pct']:.1f}% scanned)")
        ax.set_title(f"{size}-ingredient queries")
        ax.set_xlabel("k")
        ax.set_xticks(KS)
        ax.grid(alpha=0.3)
        ax.set_ylim(0, 1.05)
        ax.legend(fontsize=8)
    axes[0].set_ylabel("recall@k (LSH vs exact)")
    plt.tight_layout()
    plt.savefig("results/recall_vs_k.png", dpi=150)
    print("Saved chart to results/recall_vs_k.png")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 30_000)
