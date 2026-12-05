"""Ingredient normalization (issue #6, A2).

Food.com stores ingredient names without quantities, but one food still
shows up under many spellings: "eggs", "large eggs", "egg"; "scallions",
"green onions"; "confectioners' sugar", "powdered sugar". Comparing raw
strings, a fridge with "egg" would never match a recipe that lists
"large eggs".

normalize_ingredient() turns every spelling into one canonical name:
  1. lowercase, remove accents, drop "(...)" and anything after a comma
  2. drop leading quantities and units  ("2 cups flour" -> "flour")
  3. drop descriptor words              ("large eggs" -> "eggs")
  4. make the last word singular        ("eggs" -> "egg")
  5. merge synonyms                     ("scallion" -> "green onion")

data_loader.load_recipes() applies this to every recipe. Run fridge input
through normalize_ingredients() as well, so both sides use the same names.
"""
import re
import sys
import unicodedata

# Removed only right after a number, so "pound cake" keeps its "pound".
UNITS = {
    "c", "cup", "cups", "tablespoon", "tablespoons", "tbsp", "tbs",
    "teaspoon", "teaspoons", "tsp", "oz", "ounce", "ounces", "lb", "lbs",
    "pound", "pounds", "g", "gram", "grams", "kg", "ml", "l", "liter",
    "liters", "quart", "quarts", "pint", "pints", "pinch", "dash", "can",
    "cans", "package", "packages", "pkg", "clove", "cloves", "stick",
    "sticks", "slice", "slices",
}

# Words about size, freshness or preparation rather than the food itself.
DESCRIPTORS = {
    "fresh", "freshly", "large", "small", "medium", "extra-large", "jumbo",
    "chopped", "minced", "diced", "sliced", "grated", "shredded", "crushed",
    "peeled", "trimmed", "softened", "melted", "beaten", "cold", "warm",
    "boiling", "frozen", "thawed", "dried", "cooked", "canned", "ripe",
    "boneless", "skinless", "lean", "extra", "virgin", "extra-virgin",
    "unsalted", "salted", "organic", "low-fat", "lowfat", "fat-free",
    "nonfat", "non-fat", "reduced-fat", "low-sodium", "reduced-sodium",
}

# Last words that the simple plural rules in _singular() would get wrong.
SINGULAR_EXCEPTIONS = {
    "molasses": "molasses",
    "leaves": "leaf",
    "halves": "half",
    "loaves": "loaf",
    "cookies": "cookie",
    "brownies": "brownie",
    "pies": "pie",
    "chilies": "chili",
    "chillies": "chili",
}

# One canonical name for different spellings of the same food.
# Keys are names after steps 1-4 (lowercase, singular, no descriptors).
SYNONYMS = {
    "scallion": "green onion",
    "spring onion": "green onion",
    "garbanzo bean": "chickpea",
    "garbanzo": "chickpea",
    "chick pea": "chickpea",
    "confectioners sugar": "powdered sugar",
    "icing sugar": "powdered sugar",
    "all-purpose flour": "flour",
    "all purpose flour": "flour",
    "plain flour": "flour",
    "garlic clove": "garlic",
    "kosher salt": "salt",
    "sea salt": "salt",
    "table salt": "salt",
    "pepper": "black pepper",
    "ground pepper": "black pepper",
    "ground black pepper": "black pepper",
    "half and half": "half-and-half",
    "half-and-half cream": "half-and-half",
    "corn starch": "cornstarch",
    "courgette": "zucchini",
    "aubergine": "eggplant",
    "prawn": "shrimp",
    "hamburger": "ground beef",
    "chicken breast half": "chicken breast",
    "cilantro leaf": "cilantro",
}

# Single entries that are really two ingredients.
SPLITS = {
    "salt and pepper": ("salt", "black pepper"),
    "salt and black pepper": ("salt", "black pepper"),
    "salt and ground pepper": ("salt", "black pepper"),
    "salt and ground black pepper": ("salt", "black pepper"),
}

_NUMBER = re.compile(r"^\d+(?:[./-]\d+)*$")  # 2, 1/2, 1-1/2, 2.5


def _tokens(raw):
    """Step 1: lowercase ASCII words, without notes in parentheses or after a comma."""
    text = unicodedata.normalize("NFKD", str(raw)).replace("⁄", "/")  # ½ -> 1/2
    text = text.encode("ascii", "ignore").decode("ascii").lower()         # ñ -> n
    text = re.sub(r"\([^)]*\)", " ", text)
    text = text.split(",")[0].replace("&", " and ")
    text = re.sub(r"['`]", "", text)
    text = re.sub(r"[^a-z0-9/.\- ]", " ", text)
    return [t.strip(".-") for t in text.split() if t.strip(".-")]


def _singular(word):
    """Step 4: a small set of English plural rules, plus SINGULAR_EXCEPTIONS."""
    if word in SINGULAR_EXCEPTIONS:
        return SINGULAR_EXCEPTIONS[word]
    if len(word) <= 3 or not word.endswith("s") or word.endswith(("ss", "us", "is")):
        return word                      # "swiss", "asparagus", "hummus"
    if word.endswith("ies"):
        return word[:-3] + "y"           # cherries -> cherry
    if word.endswith(("oes", "ches", "shes", "xes")):
        return word[:-2]                 # tomatoes -> tomato, peaches -> peach
    return word[:-1]                     # eggs -> egg, olives -> olive


def normalize_ingredient(raw):
    """Canonical name for one ingredient string ('' if nothing is left)."""
    tokens = _tokens(raw)
    while tokens and _NUMBER.match(tokens[0]):        # step 2
        tokens.pop(0)
        if tokens and tokens[0] in UNITS:
            tokens.pop(0)
    if tokens and tokens[0] == "of":                   # "2 cups of flour"
        tokens.pop(0)
    kept = [t for t in tokens if t not in DESCRIPTORS]  # step 3
    tokens = kept or tokens                             # "fresh" alone stays "fresh"
    if not tokens:
        return ""
    tokens[-1] = _singular(tokens[-1])
    name = " ".join(tokens)
    return SYNONYMS.get(name, name)                     # step 5


def normalize_ingredients(items):
    """Normalize a list of ingredient strings into a frozenset of canonical names.

    Names are interned (sys.intern): every recipe shares one copy of "salt"
    instead of keeping its own. For the full dataset that is about 12K string
    objects instead of about 2M, and set lookups can match by identity.
    """
    out = set()
    for raw in items:
        name = normalize_ingredient(raw)
        if name in SPLITS:
            out.update(SPLITS[name])
        elif name:
            out.add(sys.intern(name))
    return frozenset(out)
