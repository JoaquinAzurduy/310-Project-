"""Inverted index for fast fridge queries (issue #10, A6).

Build once: for every ingredient, keep the list of recipes that contain it
(its "posting list"). Only recipes in the posting lists of the fridge items
can use any fridge item, so a query scores just those candidates instead of
the whole database. Results are identical to brute_force.top_k_brute (the
tests check this). Pseudocode and complexity: docs/pseudocode/track_a.md

Run:  python inverted_index.py chicken rice broccoli
"""
from collections import defaultdict

from scoring import best_k, score_most_used


class InvertedIndex:
    def __init__(self, recipes):
        """recipes: {recipe_id: (name, frozenset_of_ingredients)}"""
        self.recipes = recipes
        postings = defaultdict(list)
        for rid, (_name, ings) in recipes.items():
            for ing in ings:
                postings[ing].append(rid)
        self.postings = dict(postings)

    def candidates(self, fridge):
        """Ids of the recipes that contain at least one fridge item."""
        found = set()
        for item in fridge:
            found.update(self.postings.get(item, ()))
        return found

    def top_k(self, fridge, k=10, score=score_most_used):
        """Same contract as brute_force.top_k_brute, but scores only candidates."""
        fridge = frozenset(fridge)
        recipes = self.recipes
        scored = (
            (score(fridge, recipes[rid][1]), rid, recipes[rid][0])
            for rid in self.candidates(fridge)
        )
        return best_k(scored, k)


def _demo():
    import argparse
    import time

    from brute_force import top_k_brute
    from data_loader import load_recipes
    from normalize import normalize_ingredients
    from scoring import SCORERS

    parser = argparse.ArgumentParser(description="Find recipes for what is in your fridge")
    parser.add_argument("fridge", nargs="*", default=["chicken", "rice", "broccoli"])
    parser.add_argument("-k", type=int, default=5, help="results per scoring rule")
    parser.add_argument("--path", help="recipe CSV (default: full dataset, else the sample)")
    args = parser.parse_args()

    recipes = load_recipes(args.path)
    start = time.perf_counter()
    index = InvertedIndex(recipes)
    build_ms = (time.perf_counter() - start) * 1000
    fridge = normalize_ingredients(args.fridge)
    print(f"{len(recipes):,} recipes, index built in {build_ms:.0f} ms")
    print(f"fridge: {', '.join(sorted(fridge))}")
    print(f"recipes using at least one fridge item: {len(index.candidates(fridge)):,}")

    for rule, score in SCORERS.items():
        start = time.perf_counter()
        slow = top_k_brute(fridge, recipes, args.k, score)
        brute_ms = (time.perf_counter() - start) * 1000
        start = time.perf_counter()
        fast = index.top_k(fridge, args.k, score)
        index_ms = (time.perf_counter() - start) * 1000
        same = "same results" if slow == fast else "RESULTS DIFFER"
        print(f"\n== {rule}: brute force {brute_ms:.1f} ms, index {index_ms:.1f} ms ({same})")
        for rid, name, value in fast:
            missing = sorted(recipes[rid][1] - fridge)
            print(f"  {value:7.3f}  {name}  (missing {len(missing)}: {', '.join(missing[:6])})")


if __name__ == "__main__":
    _demo()
