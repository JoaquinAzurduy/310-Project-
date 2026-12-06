"""Loads and cleans recipes for the demo, and records what the cleaning did.

Reads data/recipes_ingredients.csv.zip (or the unzipped .csv) and returns the
project-wide recipe format {recipe_id: (name, frozenset_of_ingredients)} plus
stats about the cleaning.

The full recipe text (quantities, steps, servings, tags) is too big to keep in
memory for ~490K recipes, so the first run also copies it into
data/recipe_details.sqlite, which the API reads one recipe at a time.

Star ratings come from recipes.csv in Kaggle's "Food.com - Recipes and Reviews"
dataset (columns RecipeId, AggregatedRating, ReviewCount). If data/ has neither
recipes.csv nor archive.zip, the first run downloads recipes.csv.zip from Kaggle
(api/kaggle_ratings.py) and caches the ratings in data/ratings_cache.json.
"""
import csv
import io
import json
import os
import re
import sqlite3
import zipfile
from collections import Counter
from pathlib import Path

try:
    from api import kaggle_ratings
except ImportError:                       # run as a plain script from inside api/
    import kaggle_ratings

ROOT = Path(__file__).resolve().parents[1]
DATA_CANDIDATES = [ROOT / "data" / "recipes_ingredients.csv.zip", ROOT / "data" / "recipes_ingredients.csv"]
DETAILS_DB = ROOT / "data" / "recipe_details.sqlite"
DETAIL_COLUMNS = ("description", "ingredients_raw", "steps", "servings", "serving_size", "tags")
RATINGS_CANDIDATES = [ROOT / "data" / "recipes.csv", ROOT / "data" / "recipes.csv.zip", ROOT / "data" / "archive.zip"]
RATINGS_CACHE = ROOT / "data" / "ratings_cache.json"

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


def _rows(path, member=None):
    """CSV rows from a .csv file or a .zip; `member` picks a file inside the zip by name."""
    csv.field_size_limit(10 ** 8)
    if path.suffix == ".zip":
        z = zipfile.ZipFile(path)
        names = z.namelist()
        name = next((n for n in names if member and Path(n).name == member), None)             or next(n for n in names if n.endswith(".csv"))
        handle = io.TextIOWrapper(z.open(name), encoding="utf-8")
    else:
        handle = open(path, encoding="utf-8", newline="")
    with handle:
        yield from csv.DictReader(handle)


def find_ratings():
    """The ratings file, or None. RATINGS_FILE (environment variable) overrides the search."""
    if os.environ.get("RATINGS_FILE"):
        p = Path(os.environ["RATINGS_FILE"])
        return p if p.exists() else None
    return next((p for p in RATINGS_CANDIDATES if p.exists()), None)


def load_ratings(progress=lambda msg: None):
    """Returns ({recipe_id: (average stars, review count)}, file name, note).

    Without a ratings file it downloads one from Kaggle (unless RATINGS_FILE is set or
    KAGGLE_DOWNLOAD=0). If there is still none, returns (None, None, why).
    """
    path = find_ratings()
    if path is None:
        if os.environ.get("RATINGS_FILE"):
            return None, None, f"RATINGS_FILE points to {os.environ['RATINGS_FILE']}, which doesn't exist."
        if not kaggle_ratings.enabled():
            return None, None, "Downloading star ratings from Kaggle is turned off (KAGGLE_DOWNLOAD=0)."
        try:
            path = kaggle_ratings.download(ROOT / "data", progress)
        except RuntimeError as e:
            return None, None, str(e)
    tag = _source_tag(path)
    try:
        cache = json.loads(RATINGS_CACHE.read_text(encoding="utf-8"))
        if cache.get("source") == tag:
            return {int(k): (v[0], v[1]) for k, v in cache["ratings"].items()}, path.name, None
    except (OSError, ValueError, KeyError, TypeError):
        pass
    progress(f"Reading star ratings from {path.name} (first run only)")
    ratings = {}
    for row in _rows(path, member="recipes.csv"):
        try:
            rid = int(float(row["RecipeId"]))
            stars = float(row["AggregatedRating"])
        except (KeyError, ValueError, TypeError):
            continue                                  # missing column, or "NA" for unrated
        if stars != stars:                            # NaN
            continue
        try:
            reviews = int(float(row.get("ReviewCount") or 0))
        except ValueError:
            reviews = 0
        ratings[rid] = (stars, reviews)
    if not ratings:
        raise ValueError(f"{path.name} has no usable RecipeId and AggregatedRating columns. "
                         "Use recipes.csv from Kaggle's 'Food.com - Recipes and Reviews'.")
    RATINGS_CACHE.write_text(json.dumps({"source": tag, "ratings": ratings}), encoding="utf-8")
    return ratings, path.name, None


def find_data():
    for p in DATA_CANDIDATES:
        if p.exists():
            return p
    raise FileNotFoundError(
        "No dataset found. Put recipes_ingredients.csv.zip (or .csv) in the data/ folder.")


def _source_tag(path):
    st = path.stat()
    return f"{path.name}:{st.st_size}:{int(st.st_mtime)}"


def _details_db_current(path):
    if not DETAILS_DB.exists():
        return False
    try:
        with sqlite3.connect(DETAILS_DB) as db:
            row = db.execute("SELECT value FROM meta WHERE key = 'source'").fetchone()
        return bool(row) and row[0] == _source_tag(path)
    except sqlite3.Error:
        return False


class _DetailsWriter:
    """Writes recipe text to a temporary database, swapped in only when complete."""

    def __init__(self, path):
        self.source = _source_tag(path)
        self.tmp = DETAILS_DB.with_suffix(".sqlite.tmp")
        self.tmp.unlink(missing_ok=True)
        self.db = sqlite3.connect(self.tmp)
        self.db.execute("PRAGMA journal_mode = OFF")
        self.db.execute("PRAGMA synchronous = OFF")
        cols = ", ".join(f"{c} TEXT" for c in DETAIL_COLUMNS)
        self.db.execute(f"CREATE TABLE recipes (id INTEGER PRIMARY KEY, name TEXT, {cols})")
        self.db.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
        self.batch = []

    def add(self, rid, name, row):
        self.batch.append((rid, name, *(row.get(c, "") for c in DETAIL_COLUMNS)))
        if len(self.batch) >= 5000:
            self._flush()

    def _flush(self):
        marks = ", ".join("?" * (2 + len(DETAIL_COLUMNS)))
        self.db.executemany(f"INSERT INTO recipes VALUES ({marks})", self.batch)
        self.batch = []

    def finish(self):
        self._flush()
        self.db.execute("INSERT INTO meta VALUES ('source', ?)", (self.source,))
        self.db.commit()
        self.db.close()
        os.replace(self.tmp, DETAILS_DB)


def load(n=None, progress=lambda msg: None, min_rating=None):
    """Returns (recipes, cleaner, stats, ratings) for the first n usable recipes (all when n is None).

    With a ratings file and min_rating set, keeps only recipes rated min_rating stars or more:
    unrated recipes are dropped too. Without a ratings file, ratings is None and nothing is dropped.
    """
    path = find_data()
    writer = None if _details_db_current(path) else _DetailsWriter(path)
    progress("Reading recipes" + (" and saving recipe details (first run only)" if writer else ""))
    raw, seen = [], set()
    parse_failures = duplicate_ids = empty = 0
    for count, row in enumerate(_rows(path), 1):
        if count % 50_000 == 0:
            progress(f"Reading recipes ({count:,} rows so far)")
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
        name = row["name"].strip() or f"Recipe {rid}"
        if writer:
            writer.add(rid, name, row)
        if n is None or len(raw) < n:
            raw.append((rid, name, ings))
        elif not writer:
            break
    if writer:
        progress("Saving recipe details")
        writer.finish()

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

    ratings, ratings_source, ratings_note = load_ratings(progress)
    rating_stats = {"ratings_source": ratings_source, "ratings_note": ratings_note, "min_rating": None}
    if ratings is not None and min_rating is not None:
        before = len(recipes)
        unrated = sum(1 for rid in recipes if rid not in ratings)
        recipes = {rid: v for rid, v in recipes.items() if rid in ratings and ratings[rid][0] >= min_rating}
        rating_stats.update(min_rating=min_rating, before_rating_filter=before,
                            unrated_removed=unrated, low_rated_removed=before - unrated - len(recipes))

    clean_counts = Counter(i for _, ings in recipes.values() for i in ings)
    top = clean_counts.most_common(15)
    hist = Counter(min(s, 15) for s in sizes_after)
    stats = {
        "source": path.name,
        "recipes": len(recipes),
        "rows_requested": n,
        "parse_failures": parse_failures,
        "duplicate_ids": duplicate_ids,
        "empty_recipes": empty + (len(raw) - rating_stats.get("before_rating_filter", len(recipes))),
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
        **rating_stats,
    }
    return recipes, cleaner, stats, ratings
