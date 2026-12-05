"""Loads and cleans recipes for the demo, and records what the cleaning did.

Reads data/recipes_ingredients.csv.zip (or the unzipped .csv) and returns the
project-wide recipe format {recipe_id: (name, frozenset_of_ingredients)} plus
stats for the demo's data view.
"""
import csv
import io
import json
import re
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_CANDIDATES = [ROOT / "data" / "recipes_ingredients.csv.zip", ROOT / "data" / "recipes_ingredients.csv"]

# Words that describe preparation, not the ingredient itself.
PREP_WORDS = {
    "chopped", "minced", "diced", "sliced", "shredded", "grated", "melted", "softened",
    "fresh", "freshly", "crushed", "peeled", "cubed", "beaten", "finely", "coarsely",
    "thinly", "cooked", "drained", "rinsed", "divided", "optional", "large", "small",
    "medium", "halved", "quartered", "trimmed", "packed", "lightly", "boneless",
    "skinless", "uncooked", "frozen", "thawed", "chilled", "warm", "cold",
}
# Same ingredient written different ways (applied after plurals are merged).
CANONICAL = {
    "garlic clove": "garlic", "clove garlic": "garlic", "garlic powder": "garlic powder",
    "scallion": "green onion", "spring onion": "green onion",
    "unsalted butter": "butter", "salted butter": "butter", "margarine": "butter",
    "extra virgin olive oil": "olive oil", "all-purpose flour": "flour", "plain flour": "flour",
    "granulated sugar": "sugar", "white sugar": "sugar", "kosher salt": "salt",
    "sea salt": "salt", "table salt": "salt", "ground black pepper": "black pepper",
    "salt and pepper": "salt", "salt & pepper": "salt", "salt pepper": "salt",
    "salt and black pepper": "salt", "pepper salt": "salt", "egg white": "egg white",
}
# Pantry staples: almost everyone has them, so they would match every fridge.
STAPLES = {
    "salt", "pepper", "black pepper", "water", "oil", "olive oil", "vegetable oil",
    "canola oil", "butter", "sugar", "flour", "cooking spray", "ice", "baking soda",
    "baking powder",
}


def _basic_clean(s):
    s = s.lower().replace("’", "'")
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"[^a-z&' -]", " ", s)
    words = [w for w in s.split() if w not in PREP_WORDS]
    return " ".join(words).strip(" -'")


def _singular(s, known):
    """'chicken breasts' -> 'chicken breast' when the singular form also occurs."""
    if s.endswith("oes") and s[:-2] in known:
        return s[:-2]
    if s.endswith("ies") and s[:-3] + "y" in known:
        return s[:-3] + "y"
    if s.endswith("s") and not s.endswith(("ss", "us", "is")) and s[:-1] in known:
        return s[:-1]
    return s


class Cleaner:
    """Normalizes ingredient strings. Plural merging is learned from the data."""

    def __init__(self, basic_counts):
        self.known = set(basic_counts)

    def __call__(self, raw):
        s = _basic_clean(raw)
        if not s:
            return ""
        s = _singular(s, self.known)
        return CANONICAL.get(s, s)


def _rows(path):
    csv.field_size_limit(10 ** 8)
    if path.suffix == ".zip":
        z = zipfile.ZipFile(path)
        name = next(n for n in z.namelist() if n.endswith(".csv"))
        handle = io.TextIOWrapper(z.open(name), encoding="utf-8")
    else:
        handle = open(path, encoding="utf-8", newline="")
    with handle:
        yield from csv.DictReader(handle)


def find_data():
    for p in DATA_CANDIDATES:
        if p.exists():
            return p
    raise FileNotFoundError(
        "No dataset found. Put recipes_ingredients.csv.zip (or .csv) in the data/ folder.")


def load(n=50_000, progress=lambda msg: None):
    """Returns (recipes, cleaner, stats) for the first n usable recipes."""
    path = find_data()
    progress(f"Reading {path.name}")
    raw, seen = [], set()
    parse_failures = duplicate_ids = empty = 0
    for row in _rows(path):
        try:
            rid = int(row["id"])
            ings = json.loads(row["ingredients"])
        except (ValueError, KeyError, json.JSONDecodeError):
            parse_failures += 1
            continue
        if rid in seen:
            duplicate_ids += 1
            continue
        if not ings:
            empty += 1
            continue
        seen.add(rid)
        raw.append((rid, row["name"].strip() or f"Recipe {rid}", ings))
        if len(raw) == n:
            break

    progress("Cleaning ingredient names")
    raw_counts = Counter(i.strip().lower() for _, _, ings in raw for i in ings)
    basic_counts = Counter(_basic_clean(i) for _, _, ings in raw for i in ings)
    cleaner = Cleaner(basic_counts)

    recipes, staples_removed, changed = {}, 0, Counter()
    sizes_before, sizes_after = [], []
    for rid, name, ings in raw:
        clean = set()
        for i in ings:
            c = cleaner(i)
            if not c:
                continue
            if c != i.strip().lower():
                changed[(i.strip().lower(), c)] += 1
            if c in STAPLES:
                staples_removed += 1
                continue
            clean.add(c)
        sizes_before.append(len(set(ings)))
        if clean:
            recipes[rid] = (name, frozenset(clean))
            sizes_after.append(len(clean))

    clean_counts = Counter(i for _, ings in recipes.values() for i in ings)
    top = clean_counts.most_common(15)
    hist = Counter(min(s, 15) for s in sizes_after)
    stats = {
        "source": path.name,
        "recipes": len(recipes),
        "rows_requested": n,
        "parse_failures": parse_failures,
        "duplicate_ids": duplicate_ids,
        "empty_recipes": empty + (len(raw) - len(recipes)),
        "distinct_before": len(raw_counts),
        "distinct_after": len(clean_counts),
        "singletons_before": sum(1 for c in raw_counts.values() if c == 1),
        "singletons_after": sum(1 for c in clean_counts.values() if c == 1),
        "staple_mentions_removed": staples_removed,
        "avg_ingredients_before": round(sum(sizes_before) / max(len(sizes_before), 1), 2),
        "avg_ingredients_after": round(sum(sizes_after) / max(len(sizes_after), 1), 2),
        "top_ingredients": [{"name": k, "recipes": v, "share": round(v / len(recipes), 4)} for k, v in top],
        "size_histogram": [{"size": s, "recipes": hist.get(s, 0)} for s in range(1, 16)],
        "examples": [{"raw": a, "clean": b, "count": c}
                     for (a, b), c in changed.most_common(200) if a != b][:10],
        "staples": sorted(STAPLES),
    }
    return recipes, cleaner, stats
