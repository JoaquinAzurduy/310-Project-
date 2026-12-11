"""Shared setup for the experiments: the same recipes, sizes and fridges for every algorithm."""
import gc
import random
import statistics
import time
from pathlib import Path

from fridge import load_recipes

RESULTS = Path(__file__).resolve().parents[1] / "results"     # 310-project/results
SEED = 310
SIZES = [5_000, 10_000, 25_000, 50_000, 100_000, 150_000, 200_000, None]   # None = every recipe
NUM_FRIDGES = 20
FRIDGE_SIZE = 3
K = 10


def setup():
    """(recipes, ordered ids, fridges).

    The ids are shuffled once with a fixed seed, and the collection of size n is the
    first n of them, so every size contains the smaller ones. The fridges are drawn once:
    3 random ingredients of a random recipe. So every
    algorithm and every size gets exactly the same queries.
    """
    recipes, _ = load_recipes()
    rng = random.Random(SEED)
    ids = sorted(recipes)
    rng.shuffle(ids)
    pool = sorted(rid for rid, r in recipes.items() if len(r.ingredients) >= FRIDGE_SIZE)
    fridges = [frozenset(rng.sample(sorted(recipes[rid].ingredients), FRIDGE_SIZE))
               for rid in rng.sample(pool, NUM_FRIDGES)]
    return recipes, ids, fridges


def subset(recipes, ids, n):
    """A fresh collection of the first n shuffled ids, laid out in memory like a newly loaded file.

    Which recipes are in it is random (the first n of the shuffled ids), but they are visited in
    load order and every recipe is copied into new objects. Without the copy, a subset reuses
    objects scattered through the full collection's memory, so small subsets got more cache misses
    per recipe than the full set, and brute force looked sublinear. With it, every size is measured
    under the same conditions.
    """
    chosen = set(ids if n is None else ids[:n])
    return {rid: r._replace(ingredients=frozenset(list(r.ingredients)))
            for rid, r in recipes.items() if rid in chosen}


def timed(fn, repeat):
    """Median wall-clock seconds over `repeat` runs, and the last result.

    Garbage collection is paused while timing (as Python's timeit does), so a collection pass
    triggered by earlier allocations is not charged to whichever search happens to be running.
    """
    times, out = [], None
    gc.collect()
    gc.disable()
    try:
        for _ in range(repeat):
            t = time.perf_counter()
            out = fn()
            times.append(time.perf_counter() - t)
    finally:
        gc.enable()
    return statistics.median(times), out
