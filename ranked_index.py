"""Ranked inverted index: brute force's exact top-k without scoring every candidate.

Joaquin's InvertedIndex (inverted_index.py) only reads the posting lists of the
fridge items, but it still scores every recipe in them: about 17% of the
database for a typical 3-4 item fridge, so it is only 1.3-2x faster than brute
force (docs/pseudocode/track_a.md, "Why the index is faster").

RankedIndex keeps Joaquin's index and adds one idea: number the recipes in the
order the most_used score ranks them, and keep every posting list sorted by
that number. Then the best recipes for a fridge are at the FRONT of the lists,
and the search can stop as soon as it has k of them.

Ranking (scoring.score_most_used, ties by recipe id, exactly as brute force):
    1. most fridge items used (overlap j), then
    2. fewest total ingredients, then
    3. lowest recipe id.
Within one overlap level, 2 and 3 are fixed per recipe, so they are the rank.

Pseudocode, complexity and why it returns the same answer as brute force:
docs/pseudocode/ranked_index.md. Other scoring rules fall back to the plain
InvertedIndex.top_k, so results are always identical to top_k_brute.

Run:  python ranked_index.py chicken rice broccoli
"""
import heapq
from itertools import combinations

from inverted_index import InvertedIndex
from scoring import score_most_used


class RankedIndex(InvertedIndex):
    def __init__(self, recipes):
        """recipes: {recipe_id: (name, frozenset_of_ingredients)}"""
        super().__init__(recipes)                  # Joaquin's posting lists
        # rank -> recipe id, in most_used order within an overlap level
        self.order = sorted(recipes, key=lambda rid: (len(recipes[rid][1]), rid))
        rank = {rid: r for r, rid in enumerate(self.order)}
        # Each posting list twice: as a set (fast "contains") and sorted by rank.
        self.rank_sets = {ing: {rank[rid] for rid in ids} for ing, ids in self.postings.items()}
        self.rank_lists = {ing: sorted(s) for ing, s in self.rank_sets.items()}

    def top_k(self, fridge, k=10, score=score_most_used):
        """Same contract and same results as brute_force.top_k_brute."""
        if score is not score_most_used:
            return super().top_k(fridge, k, score)
        fridge = frozenset(fridge)
        out = []
        for r in self.top_ranks(fridge, k):
            rid = self.order[r]
            name, ings = self.recipes[rid]
            out.append((rid, name, score(fridge, ings)))
        return out

    def top_ranks(self, fridge, k):
        """Ranks of the k best recipes, best first."""
        items = sorted(f for f in set(fridge) if f in self.rank_sets)
        found = []
        for j in range(len(items), 0, -1):         # overlap level: all items, then fewer
            need = k - len(found)
            if need <= 0:
                break
            level = []
            for subset in combinations(items, j):  # recipes that use EXACTLY these items
                others = [self.rank_sets[f] for f in items if f not in subset]
                if j == 1:
                    level += self._walk(self.rank_lists[subset[0]], others, need)
                else:
                    inside = sorted((self.rank_sets[f] for f in subset), key=len)
                    exact = inside[0].intersection(*inside[1:]).difference(*others)
                    level += heapq.nsmallest(need, exact)
            found += heapq.nsmallest(need, level)
        return found[:k]

    @staticmethod
    def _walk(ranks, others, need):
        """The first `need` ranks in a sorted posting list that use no other fridge item.

        This is where the early stop pays off: a common item such as onion has a
        posting list of tens of thousands of recipes, but we read only until we
        have `need` of them.
        """
        out = []
        for r in ranks:
            if not any(r in s for s in others):
                out.append(r)
                if len(out) == need:
                    break
        return out


def _demo():
    import argparse
    import time

    from brute_force import top_k_brute
    from data_loader import load_recipes
    from normalize import normalize_ingredients

    parser = argparse.ArgumentParser(description="Find recipes for what is in your fridge")
    parser.add_argument("fridge", nargs="*", default=["chicken", "rice", "broccoli"])
    parser.add_argument("-k", type=int, default=10)
    parser.add_argument("--path", help="recipe CSV (default: full dataset, else the sample)")
    args = parser.parse_args()

    recipes = load_recipes(args.path)
    index = RankedIndex(recipes)
    fridge = normalize_ingredients(args.fridge)
    timings = {}
    for name, search in [("brute force", lambda: top_k_brute(fridge, recipes, args.k)),
                         ("inverted index", lambda: InvertedIndex.top_k(index, fridge, args.k)),
                         ("ranked index", lambda: index.top_k(fridge, args.k))]:
        start = time.perf_counter()
        results = search()
        timings[name] = ((time.perf_counter() - start) * 1000, results)
    same = len({tuple(r) for _ms, r in timings.values()}) == 1
    print(f"{len(recipes):,} recipes; fridge: {', '.join(sorted(fridge))}")
    print("  ".join(f"{name} {ms:.2f} ms" for name, (ms, _r) in timings.items()),
          "(same results)" if same else "(RESULTS DIFFER)")
    for rid, name, value in timings["ranked index"][1]:
        print(f"  {value:7.3f}  {name}")


if __name__ == "__main__":
    _demo()
