import ast
import pandas as pd


def load_recipes(path="data/RAW_recipes.csv"):
    """Returns {recipe_id: (name, frozenset_of_ingredients)}."""
    df = pd.read_csv(path, usecols=["id", "name", "ingredients"])
    recipes = {}
    for rid, name, ings in zip(df["id"], df["name"], df["ingredients"]):
        recipes[rid] = (name, frozenset(ast.literal_eval(ings)))
    return recipes


def jaccard(a, b):
    """|A ∩ B| / |A ∪ B|, 0.0 if both are empty."""
    union = len(a | b)
    return len(a & b) / union if union else 0.0


def nearest_recipes(query, recipes, k=10):
    """Exact brute-force top-k: score every recipe against the query."""
    query = frozenset(query)
    scored = [(rid, name, jaccard(query, ings))
              for rid, (name, ings) in recipes.items()]
    scored.sort(key=lambda t: t[2], reverse=True)
    return scored[:k]


if __name__ == "__main__":
    recipes = load_recipes()
    for rid, name, score in nearest_recipes({"eggs", "milk", "cheese"}, recipes, k=5):
        print(f"{score:.3f}  {name}")