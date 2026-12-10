"""What's in My Fridge? Find the recipes closest to what you have (all rated 3.5 stars or higher).

Examples (run from code/):
    python find_recipes.py egg milk cheese
    python find_recipes.py chicken rice broccoli --method lsh -k 5

Both algorithms run by default, so you can compare their answers and times:
  brute  - Algorithm 1: checks every recipe (exact)
  lsh    - Algorithms 2-4: MinHash + LSH, scores only candidate recipes (approximate set, exact scores)
"""
import argparse
import sys
import time

from fridge import LSHIndex, brute_force_top_k, load_recipes
from fridge.common import recall_at_k
from fridge.lsh import BANDS, NUM_HASHES


def show(title, results, recipes, fridge, ms, extra=""):
    print(f"\n{title}: {ms:.2f} ms{extra}")
    if not results:
        print("  No recipe shares an ingredient with your fridge.")
        return
    for rank, (rid, score) in enumerate(results, 1):
        r = recipes[rid]
        have = sorted(fridge & r.ingredients)
        need = len(r.ingredients) - len(have)
        print(f"  {rank:2}. J = {score:.3f}  {r.rating:.1f} stars  {r.name[:48]:48}  "
              f"uses {', '.join(have)}; needs {need} more")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("items", nargs="+", help="what is in your fridge, e.g. egg milk cheese")
    ap.add_argument("--method", choices=["both", "brute", "lsh"], default="both")
    ap.add_argument("-k", type=int, default=10, help="how many recipes to show (default 10)")
    ap.add_argument("--bands", type=int, default=BANDS, help=f"LSH bands b (default {BANDS})")
    ap.add_argument("--hashes", type=int, default=NUM_HASHES, help=f"MinHash functions H = b*r (default {NUM_HASHES})")
    args = ap.parse_args()

    t = time.perf_counter()
    recipes, norm = load_recipes()
    print(f"Loaded {len(recipes):,} recipes (all rated 3.5 stars or higher) in {time.perf_counter() - t:.1f} s.")
    fridge = norm.fridge(args.items)
    print(f"Your fridge: {', '.join(sorted(fridge)) or '(nothing searchable; pantry staples are ignored)'}")

    exact = None
    if args.method in ("both", "brute"):
        t = time.perf_counter()
        exact = brute_force_top_k(fridge, recipes, args.k)
        show("Brute force (checked every recipe)", exact, recipes, fridge, (time.perf_counter() - t) * 1000)

    if args.method in ("both", "lsh"):
        t = time.perf_counter()
        index = LSHIndex(recipes, num_hashes=args.hashes, bands=args.bands)
        build = time.perf_counter() - t
        t = time.perf_counter()
        approx, cands = index.top_k(fridge, args.k, with_stats=True)
        ms = (time.perf_counter() - t) * 1000
        extra = (f"  (index built once in {build:.1f} s: {index.bands} bands x {index.rows} rows; "
                 f"re-scored {cands:,} candidates instead of {index.indexed:,} recipes)")
        show("MinHash + LSH", approx, recipes, fridge, ms, extra)
        if exact:
            found = round(recall_at_k(exact, approx) * len(exact))
            print(f"\nLSH found {found} of brute force's top {len(exact)} "
                  "(a different recipe with the same score as brute force's last one also counts).")


if __name__ == "__main__":
    main()
