"""Loads the recipe data: recipes_rated_3_5.csv, in the code folder.

That file holds the 215,240 Food.com recipes rated 3.5 stars or higher, one row each, with all of
their information: name, minutes, tags, steps, description, ingredients, ... plus rating,
review_count, servings and ingredients_clean.

ingredients_clean holds normalized names ("Large Eggs" -> egg) with pantry staples (salt, oil,
flour, ...) removed, because almost every kitchen has them and they would match every fridge.
The Normalizer below cleans what a user types into the fridge the same way.
"""
import ast
import csv
import pickle
import re
import tempfile
from pathlib import Path
from typing import NamedTuple, Optional

ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = ROOT / "recipes_rated_3_5.csv"
CACHE_DIR = Path(tempfile.gettempdir()) / "whats_in_my_fridge"     # speeds up later loads; safe to delete
CACHE = CACHE_DIR / "recipes_cache.pkl"
CACHE_VERSION = 5


class Recipe(NamedTuple):
    name: str
    ingredients: frozenset
    rating: Optional[float]
    reviews: int


# ---- Ingredient names ----------------------------------------------------------
# Words that describe preparation or size, not the ingredient itself.
PREP_WORDS = {
    "chopped", "minced", "diced", "sliced", "shredded", "grated", "melted", "softened",
    "fresh", "freshly", "crushed", "peeled", "cubed", "beaten", "finely", "coarsely",
    "thinly", "cooked", "drained", "rinsed", "divided", "optional", "large", "small",
    "medium", "halved", "quartered", "trimmed", "packed", "lightly", "boneless",
    "skinless", "uncooked", "frozen", "thawed", "chilled", "warm", "cold",
}
# The same ingredient written different ways (applied after plurals are merged).
SYNONYMS = {
    "garlic clove": "garlic", "clove garlic": "garlic",
    "scallion": "green onion", "spring onion": "green onion",
    "unsalted butter": "butter", "salted butter": "butter", "margarine": "butter",
    "extra virgin olive oil": "olive oil", "all-purpose flour": "flour", "plain flour": "flour",
    "granulated sugar": "sugar", "white sugar": "sugar", "kosher salt": "salt",
    "sea salt": "salt", "table salt": "salt", "ground black pepper": "black pepper",
    "pepper": "black pepper", "salt and pepper": "salt",
}
# Pantry staples: nearly everyone has them, so they are not part of the matching.
STAPLES = frozenset({
    "salt", "black pepper", "water", "oil", "olive oil", "vegetable oil", "canola oil",
    "butter", "sugar", "flour", "cooking spray", "ice", "baking soda", "baking powder",
})


def basic_clean(text):
    """Lowercase, drop parentheses, punctuation and preparation words."""
    s = text.lower().replace("’", "'")
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"[^a-z&' -]", " ", s)
    return " ".join(w for w in s.split() if w not in PREP_WORDS).strip(" -'")


class Normalizer:
    """Maps an ingredient string to one canonical name.

    Plurals are merged only when the singular also occurs in the data, so
    "eggs" -> "egg" but "couscous" stays "couscous".
    """

    def __init__(self, known_names):
        self.known = set(known_names)

    def singular(self, s):
        if s.endswith("oes") and s[:-2] in self.known:
            return s[:-2]
        if s.endswith("ies") and s[:-3] + "y" in self.known:
            return s[:-3] + "y"
        if s.endswith("s") and not s.endswith(("ss", "us", "is")) and s[:-1] in self.known:
            return s[:-1]
        return s

    def __call__(self, text):
        s = basic_clean(text)
        if not s:
            return ""
        s = self.singular(s)
        return SYNONYMS.get(s, s)

    def fridge(self, items):
        """Normalizes what the user typed; staples and blanks are dropped."""
        out = {self(i) for i in items}
        return frozenset(i for i in out if i and i not in STAPLES)


# ---- Reading the files ------------------------------------------------------------
def parse_rating(text):
    try:
        v = float(text)
    except (TypeError, ValueError):
        return None
    return None if v != v else v        # "NA" or NaN -> unrated


def csv_rows(path):
    csv.field_size_limit(10 ** 8)
    with open(path, encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


def load_recipes(path=DATA_FILE, use_cache=True):
    """Returns ({recipe_id: Recipe}, Normalizer) from recipes_rated_3_5.csv.

    Recipe.ingredients is the ingredients_clean column. The Normalizer cleans what a user types
    the same way, using the file's ingredient names to merge plurals.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"{path.name} not found: it must be in the code folder ({path.parent}).")
    st = path.stat()
    tag = f"{CACHE_VERSION}|{path.resolve()}|{st.st_size}|{int(st.st_mtime)}"
    if use_cache and CACHE.exists():
        try:
            with open(CACHE, "rb") as f:
                cached = pickle.load(f)
            if cached["tag"] == tag:
                return cached["recipes"], Normalizer(cached["known"])
        except (OSError, pickle.UnpicklingError, KeyError, EOFError):
            pass

    recipes, known = {}, set()
    for row in csv_rows(path):
        try:
            rid = int(row["id"])
            ings = frozenset(ast.literal_eval(row["ingredients_clean"]))
        except (KeyError, ValueError, SyntaxError):
            continue
        if rid in recipes or not ings:
            continue
        name = " ".join(row.get("name", "").split()) or f"recipe {rid}"
        recipes[rid] = Recipe(name, ings, parse_rating(row.get("rating")), int(float(row.get("review_count") or 0)))
        known |= ings
    norm = Normalizer(known)

    if use_cache:
        try:
            CACHE_DIR.mkdir(exist_ok=True)
            with open(CACHE, "wb") as f:
                pickle.dump({"tag": tag, "recipes": recipes, "known": list(known)}, f,
                            protocol=pickle.HIGHEST_PROTOCOL)
        except OSError:
            pass
    return recipes, norm
