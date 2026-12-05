"""Benchmark setup for runtime testing (issue #23, D1).

Times any search method on recipe databases of growing size (1K -> 200K
recipes) and writes one CSV row per (method, size) to benchmarks/results/.

A "method" is a setup function. It gets the recipe database and returns a
query function that takes a fridge. Anything built up front (an index,
MinHash signatures, LSH buckets) is built in setup and timed separately
from the queries:

    def index_method(recipes):
        index = InvertedIndex(recipes)                  # timed as build
        return lambda fridge: index.top_k(fridge, 10)   # timed as query

    run_benchmark({"inverted_index": index_method},
                  out="benchmarks/results/my_experiment.csv")

Rohan's LSH plugs in the same way:

    def lsh_method(recipes):
        hasher = MinHasher()
        index = build_index(build_signatures(recipes, hasher))
        return lambda fridge: lsh_nearest(fridge, recipes, index, hasher, k=10)

How the timing works, so every method is measured the same way:
  * Database sizes are nested: the 1K database is the first 1,000 recipes of
    one fixed random order, the 2K one adds the next 1,000, and so on. Any
    change between sizes comes from size, not from getting different recipes.
    Each database is a compact copy, so a scan reads memory in order at
    every size (see nested_subset).
  * Every method and size answers the same fridges (make_queries).
  * Each (method, size) is measured `repeats` times; the CSV keeps the median
    (robust to a slow outlier) plus the fastest and slowest repeat.
  * Garbage collection is paused while timing, like Python's timeit.

Run the Track A example (brute force vs inverted index):
  python benchmark.py --sizes 1000 10000 --repeats 3
"""
import argparse
import csv
import gc
import os
import random
import statistics
import time

from scoring import PANTRY_BASICS

ROOT = os.path.dirname(os.path.abspath(__file__))
RESULTS_DIR = os.path.join(ROOT, "benchmarks", "results")
DEFAULT_SIZES = [1_000, 2_000, 5_000, 10_000, 20_000, 50_000, 100_000, 200_000]
FIELDS = ["method", "n_recipes", "repeats", "n_queries",
          "build_ms", "query_ms", "query_ms_min", "query_ms_max"]


def make_queries(recipes, n=20, seed=310, sizes=(3, 4)):
    """n realistic fridges of 3-4 items.

    Each fridge is 3-4 ingredients taken from one random recipe, leaving out
    pantry basics (salt, oil, ...), which live in the cupboard, not the
    fridge. Taking them from one recipe means the items go together, like
    chicken + rice + broccoli, instead of random unrelated foods.
    """
    rng = random.Random(seed)
    ids = sorted(recipes)
    queries = []
    for _attempt in range(1000 * n):
        items = sorted(recipes[rng.choice(ids)][1] - PANTRY_BASICS)
        size = rng.choice(sizes)
        if len(items) >= size:
            queries.append(frozenset(rng.sample(items, size)))
            if len(queries) == n:
                return queries
    raise ValueError("Could not find enough recipes with 3+ non-basic ingredients")


def nested_order(recipes, sizes, seed=310):
    """One fixed random order of the recipe ids; size n uses the first n."""
    if max(sizes) > len(recipes):
        raise ValueError(
            f"Asked for {max(sizes):,} recipes but only {len(recipes):,} are loaded. "
            "Use the synthetic generator (#25) to go bigger.")
    order = sorted(recipes)
    random.Random(seed).shuffle(order)
    return order


def nested_subset(recipes, order, n):
    """The size-n test database: the first n ids of `order`, copied in loaded order.

    Copying keeps the database compact in memory, like a real database of n
    recipes would be. Scanning recipes scattered across a bigger pool jumps
    around memory, and that cost grows with n: it made brute force look worse
    than linear (about 200 -> 480 ns per recipe from 1K to 200K).
    """
    chosen = set(order[:n])
    return {rid: (name, frozenset(ings))
            for rid, (name, ings) in recipes.items() if rid in chosen}


def time_method(setup, recipes, queries, repeats=5):
    """Time one method on one database.

    Returns (build_ms, query_ms): two lists with one value per repeat.
    query_ms is the average time of a single query in that repeat.
    """
    build_ms, query_ms = [], []
    for _ in range(repeats):
        gc.collect()
        gc.disable()
        try:
            start = time.perf_counter()
            query = setup(recipes)
            build_ms.append((time.perf_counter() - start) * 1000)

            query(queries[0])  # warm-up, not timed
            start = time.perf_counter()
            for fridge in queries:
                query(fridge)
            query_ms.append((time.perf_counter() - start) * 1000 / len(queries))
        finally:
            gc.enable()
    return build_ms, query_ms


def run_benchmark(methods, recipes=None, sizes=DEFAULT_SIZES, repeats=5,
                  n_queries=20, out=None, seed=310, verbose=True):
    """Time every method at every database size.

    methods: {name: setup_function}, see the top of this file
    recipes: {id: (name, ingredients)}; default: data_loader.load_recipes()
    out:     CSV path to write (folders are created); None = don't write
    Returns the rows as a list of dicts with the FIELDS columns.
    """
    if recipes is None:
        from data_loader import load_recipes
        recipes = load_recipes()
    sizes = sorted(sizes)
    order = nested_order(recipes, sizes, seed)
    queries = make_queries(recipes, n_queries, seed)

    rows = []
    for n in sizes:
        db = nested_subset(recipes, order, n)
        for name, setup in methods.items():
            build_ms, query_ms = time_method(setup, db, queries, repeats)
            row = {
                "method": name,
                "n_recipes": n,
                "repeats": repeats,
                "n_queries": len(queries),
                "build_ms": round(statistics.median(build_ms), 4),
                "query_ms": round(statistics.median(query_ms), 4),
                "query_ms_min": round(min(query_ms), 4),
                "query_ms_max": round(max(query_ms), 4),
            }
            rows.append(row)
            if verbose:
                print(f"{name:>16}  {n:>8,} recipes   build {row['build_ms']:9.1f} ms"
                      f"   query {row['query_ms']:8.3f} ms")
    if out:
        write_csv(rows, out)
        if verbose:
            shown = os.path.abspath(out)
            if shown.startswith(ROOT + os.sep):
                shown = os.path.relpath(shown, ROOT)
            print(f"\nWrote {len(rows)} rows to {shown}")
    return rows


def write_csv(rows, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


# --- Track A methods, used by the command-line run below ---------------------

def brute_force_method(recipes, k=10):
    from brute_force import top_k_brute
    return lambda fridge: top_k_brute(fridge, recipes, k)


def inverted_index_method(recipes, k=10):
    from inverted_index import InvertedIndex
    index = InvertedIndex(recipes)
    return lambda fridge: index.top_k(fridge, k)


TRACK_A_METHODS = {
    "brute_force": brute_force_method,
    "inverted_index": inverted_index_method,
}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Time brute force vs inverted index")
    parser.add_argument("--sizes", type=int, nargs="+", default=DEFAULT_SIZES)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--queries", type=int, default=20, help="fridges per measurement")
    parser.add_argument("--out", default=os.path.join(RESULTS_DIR, "brute_vs_index.csv"))
    parser.add_argument("--path", help="recipe CSV (default: full dataset, else the sample)")
    args = parser.parse_args()

    from data_loader import load_recipes
    print("Loading recipes...")
    all_recipes = load_recipes(args.path)
    run_benchmark(TRACK_A_METHODS, all_recipes, args.sizes, args.repeats,
                  args.queries, args.out)
