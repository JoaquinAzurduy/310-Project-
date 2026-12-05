import pytest

from normalize import normalize_ingredient, normalize_ingredients


@pytest.mark.parametrize("raw, expected", [
    # case, spaces, plurals
    ("Eggs", "egg"),
    ("  large   eggs ", "egg"),
    ("tomatoes", "tomato"),
    ("cherries", "cherry"),
    ("peaches", "peach"),
    ("olives", "olive"),
    ("bay leaves", "bay leaf"),
    ("cookies", "cookie"),
    # words that end in "s" but are not plurals
    ("molasses", "molasses"),
    ("asparagus", "asparagus"),
    ("hummus", "hummus"),
    ("swiss cheese", "swiss cheese"),
    # quantities and units
    ("2 cups flour", "flour"),
    ("1 1/2 cups milk", "milk"),
    ("1 (8 ounce) package cream cheese", "cream cheese"),
    ("pound cake", "pound cake"),
    # descriptors
    ("boneless skinless chicken breasts", "chicken breast"),
    ("boneless skinless chicken breast halves", "chicken breast"),
    ("extra virgin olive oil", "olive oil"),
    ("chicken breasts, cut into strips", "chicken breast"),
    # synonyms
    ("scallions", "green onion"),
    ("green onions", "green onion"),
    ("confectioners' sugar", "powdered sugar"),
    ("garbanzo beans", "chickpea"),
    ("fresh ground black pepper", "black pepper"),
    ("garlic cloves", "garlic"),
    ("half & half", "half-and-half"),
    # accents
    ("jalapeños", "jalapeno"),
])
def test_normalize_ingredient(raw, expected):
    assert normalize_ingredient(raw) == expected


def test_descriptor_alone_is_kept():
    assert normalize_ingredient("fresh") == "fresh"


def test_nothing_left_gives_empty_string():
    assert normalize_ingredient("") == ""
    assert normalize_ingredient("2 cups") == ""


def test_same_name_is_one_shared_string():
    (a,) = normalize_ingredients(["Eggs"])
    (b,) = normalize_ingredients(["large eggs"])
    assert a is b


def test_normalize_ingredients_merges_duplicates_and_splits():
    got = normalize_ingredients(["Eggs", "egg", "large eggs", "salt & pepper", ""])
    assert got == frozenset({"egg", "salt", "black pepper"})
    assert isinstance(got, frozenset)
