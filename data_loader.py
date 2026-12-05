"""Load the Food.com recipes (issue #5, A1) and make the 1K sample (issue #7, A3).

load_recipes() returns {recipe_id: (name, frozenset_of_ingredients)}, the
same shape as Rohan's jaccard_brute.load_recipes(), with every ingredient
name normalized (see normalize.py).

How to download the dataset: data/README.md

Run:
  python data_loader.py                 # dataset statistics
  python data_loader.py --make-sample   # write data/sample/recipes_1k.csv
"""
import argparse
import ast
import os
from collections import Counter

import pandas as pd

from normalize import normalize_ingredients

ROOT = os.path.dirname(os.path.abspath(__file__))
FULL_PATH = os.path.join(ROOT, "data", "RAW_recipes.csv")
SAMPLE_PATH = os.path.join(ROOT, "data", "sample", "recipes_1k.csv")
COLUMNS = ["id", "name", "ingredients"]


def default_path():
    """The full dataset if it has been downloaded, otherwise the 1K sample."""
    for path in (FULL_PATH, SAMPLE_PATH):
        if os.path.exists(path):
            return path
    raise FileNotFoundError(
        "No recipe data found. Put RAW_recipes.csv in data/ (see data/README.md) "
        "or use the 1K sample in data/sample/recipes_1k.csv.")


def load_recipes(path=None, normalize=True, limit=None):
    """Return {recipe_id: (name, frozenset_of_ingredients)}.

    path:      CSV with the Food.com columns id, name, ingredients
               (default: the full dataset if present, else the 1K sample)
    normalize: run every ingredient through normalize.normalize_ingredients
    limit:     read only the first `limit` rows
    """
    df = pd.read_csv(path or default_path(), usecols=COLUMNS, nrows=limit)
    recipes = {}
    for rid, name, ings in zip(df["id"], df["name"], df["ingredients"]):
        items = ast.literal_eval(ings)  # stored as the text "['egg', 'milk']"
        recipes[int(rid)] = (
            name if isinstance(name, str) else "",  # one Food.com recipe has no name
            normalize_ingredients(items) if normalize else frozenset(items),
        )
    return recipes


def make_sample(src=FULL_PATH, dst=SAMPLE_PATH, n=1000, seed=310):
    """Write n random recipes from src to dst. Keeps the raw ingredient text,
    so load_recipes() normalizes the sample exactly like the full dataset."""
    df = pd.read_csv(src, usecols=COLUMNS)
    sample = df.sample(n=min(n, len(df)), random_state=seed).sort_values("id")
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    sample[COLUMNS].to_csv(dst, index=False)
    return len(sample)


def print_stats(path=None):
    """Numbers for the report: size, effect of normalization, most common items."""
    raw = load_recipes(path, normalize=False)
    clean = load_recipes(path)
    raw_names = {i for _name, ings in raw.values() for i in ings}
    counts = Counter(i for _name, ings in clean.values() for i in ings)
    sizes = [len(ings) for _name, ings in clean.values()]
    print(f"recipes:                           {len(clean):,}")
    print(f"distinct ingredients, raw:         {len(raw_names):,}")
    print(f"distinct ingredients, normalized:  {len(counts):,}")
    print(f"average ingredients per recipe:    {sum(sizes) / len(sizes):.1f}")
    print("\nMost common ingredients (share of recipes that contain them):")
    for name, count in counts.most_common(15):
        print(f"  {count / len(clean):6.1%}  {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Food.com recipe loader")
    parser.add_argument("--make-sample", action="store_true",
                        help="write data/sample/recipes_1k.csv from data/RAW_recipes.csv")
    parser.add_argument("--path", help="CSV to read (default: full dataset, else the sample)")
    args = parser.parse_args()
    if args.make_sample:
        n = make_sample()
        print(f"Wrote {n} recipes to {os.path.relpath(SAMPLE_PATH, ROOT)}")
    else:
        print_stats(args.path)
