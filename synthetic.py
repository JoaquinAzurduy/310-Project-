"""Synthetic stress-test generator (issue #25, D3).

The real dataset stops at 231,637 recipes. To see how the methods behave
beyond that (500K, 1M, ...), this makes fake recipe databases that match
the real data in what matters for runtime:

  * the same ingredient names, and
  * how common each ingredient is: salt is in about half of the real
    recipes, so it is in about half of the fake ones; a rare spice stays rare.

Model: each ingredient f appears in each recipe independently with
probability p_f, its share of the real recipes. That keeps
  - the average recipe size (the sum of all p_f, about 9.1), which drives
    brute-force time, and
  - the posting-list lengths (about p_f * N), which drive index time.
What it does not keep: which ingredients go together (real recipes pair
soy sauce with ginger more often than chance), and very rarely a fake
recipe gets no ingredients at all.

Usage (same format as data_loader.load_recipes):
    from synthetic import make_synthetic
    recipes = make_synthetic(1_000_000)   # {id: (name, frozenset_of_ingredients)}

Run:  python synthetic.py 1000000        # generate and compare with the real data
"""
import argparse
import time
from collections import Counter

import numpy as np


def fit_frequencies(recipes):
    """Learn from real recipes: (names, shares), most common first.

    shares[i] = fraction of recipes that contain names[i].
    """
    counts = Counter(item for _name, ings in recipes.values() for item in ings)
    names = sorted(counts, key=lambda item: (-counts[item], item))
    shares = np.array([counts[item] for item in names], dtype=float) / len(recipes)
    return names, shares


def generate_recipes(n, names, shares, seed=310):
    """n fake recipes with ids 0..n-1; ingredient i is in each with probability shares[i].

    Works ingredient by ingredient: draw how many recipes get it (binomial),
    then pick that many distinct recipes. Total work is about
    N * sum(shares), the same as the number of ingredient entries produced.
    """
    rng = np.random.default_rng(seed)
    recipe_ids, ingredient_ids = [], []
    for i, p in enumerate(shares):
        k = rng.binomial(n, p)
        if k:
            recipe_ids.append(rng.choice(n, size=k, replace=False))
            ingredient_ids.append(np.full(k, i, dtype=np.int32))

    rids = np.concatenate(recipe_ids) if recipe_ids else np.zeros(0, dtype=np.int64)
    ings = np.concatenate(ingredient_ids) if ingredient_ids else np.zeros(0, dtype=np.int32)
    order = np.argsort(rids, kind="stable")          # group the entries by recipe
    ings = ings[order].tolist()
    starts = np.searchsorted(rids[order], np.arange(n + 1)).tolist()

    return {
        r: (f"synthetic recipe {r}",
            frozenset(names[j] for j in ings[starts[r]:starts[r + 1]]))
        for r in range(n)
    }


def make_synthetic(n, source=None, seed=310):
    """n fake recipes shaped like `source` (default: the real data via load_recipes)."""
    if source is None:
        from data_loader import load_recipes
        source = load_recipes()
    names, shares = fit_frequencies(source)
    return generate_recipes(n, names, shares, seed)


def compare(real, fake, top=10):
    """Print real vs fake statistics side by side."""
    def stats(recipes):
        counts = Counter(i for _name, ings in recipes.values() for i in ings)
        sizes = [len(ings) for _name, ings in recipes.values()]
        return counts, sum(sizes) / len(sizes), sizes.count(0)

    real_counts, real_avg, _ = stats(real)
    fake_counts, fake_avg, fake_empty = stats(fake)
    print(f"{'':28}{'real':>10}{'fake':>12}")
    print(f"{'recipes':28}{len(real):>10,}{len(fake):>12,}")
    print(f"{'avg ingredients per recipe':28}{real_avg:>10.2f}{fake_avg:>12.2f}")
    print(f"{'recipes with no ingredients':28}{0:>10}{fake_empty:>12,}")
    print(f"\nShare of recipes containing each of the {top} most common ingredients:")
    for name, count in real_counts.most_common(top):
        print(f"  {name:24}{count / len(real):>10.1%}{fake_counts[name] / len(fake):>12.1%}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate a fake recipe database")
    parser.add_argument("n", type=int, nargs="?", default=1_000_000, help="number of recipes")
    parser.add_argument("--seed", type=int, default=310)
    parser.add_argument("--path", help="real recipe CSV to learn from (default: full dataset)")
    args = parser.parse_args()

    from data_loader import load_recipes
    print("Loading real recipes...")
    real_recipes = load_recipes(args.path)
    start = time.perf_counter()
    fake_recipes = make_synthetic(args.n, real_recipes, args.seed)
    print(f"Generated {args.n:,} fake recipes in {time.perf_counter() - start:.1f} s\n")
    compare(real_recipes, fake_recipes)
