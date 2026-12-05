"""Indexed search: the exact top-k of brute force without scanning every recipe.

Ranking: the same as brute_force.top_k_brute with scoring.score_most_used (Joaquin, Track A):
    1. most fridge items used (overlap), then
    2. fewest total ingredients (fewest missing), then
    3. lowest recipe id.

It is Joaquin's inverted index (one posting list per ingredient) with one change: each
posting list is sorted by rank, so the search can stop as soon as it has the top k
instead of scoring every recipe that shares a fridge item.

Why not the combination index? At ~490K recipes it would need on the order of
100M precomputed keys, which doesn't fit in memory. This index keeps one posting
list per ingredient (~3.4M entries in total) and does the subset work at query time.

Build: number every recipe by its rank in (size, id) order, so between two recipes
with the same overlap the smaller rank is the better one. For each ingredient keep
its recipes' ranks as a set and as a sorted list.          O(N log N), N = total postings

Query, for overlap level j = |F| down to 1, stopping once k recipes are found:
    the recipes that use exactly the fridge subset S (|S| = j) are
        (intersection of P_i for i in S) - (union of P_i for i in F - S),
    and the best of them are the smallest ranks.
    For j = 1 walk the item's sorted list and stop after enough hits, so a common
    ingredient such as onion costs O(k) instead of O(|P_onion|).

Time: O(sum over S of min_{i in S} |P_i|  +  2^|F| * k log k) in the worst case.
It never looks at recipes that share no fridge item, and usually far fewer.
"""
import heapq
from itertools import combinations


class IndexedSearch:
    def __init__(self, recipes):
        self.recipes = recipes
        self.order = sorted(recipes, key=lambda rid: (len(recipes[rid][1]), rid))  # rank -> rid
        sets = {}
        for rank, rid in enumerate(self.order):
            for ing in recipes[rid][1]:
                sets.setdefault(ing, set()).add(rank)
        self.sets = sets
        self.lists = {ing: sorted(s) for ing, s in sets.items()}

    def nearest_recipes(self, fridge, k=10):
        """Returns [(rid, name, overlap)] in ranking order; identical to brute force."""
        items = sorted({i for i in fridge if i in self.sets})
        found = []                                          # (overlap, rank)
        for j in range(len(items), 0, -1):
            need = k - len(found)
            if need <= 0:
                break
            level = []
            for subset in combinations(items, j):
                others = [self.sets[i] for i in items if i not in subset]
                if j == 1:
                    level += self._walk(self.lists[subset[0]], others, need)
                else:
                    inside = sorted((self.sets[i] for i in subset), key=len)
                    exact = inside[0].intersection(*inside[1:]).difference(*others)
                    level += heapq.nsmallest(need, exact)
            found += [(j, rank) for rank in heapq.nsmallest(need, level)]
        return [(self.order[r], self.recipes[self.order[r]][0], ov) for ov, r in found[:k]]

    @staticmethod
    def _walk(ranks, others, need):
        """First `need` ranks in the sorted list that are in none of the other fridge sets."""
        out = []
        for r in ranks:
            if not any(r in s for s in others):
                out.append(r)
                if len(out) == need:
                    break
        return out
