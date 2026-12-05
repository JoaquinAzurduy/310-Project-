import pandas as pd
import pytest

from data_loader import load_recipes, make_sample

ROWS = [
    ("scrambled eggs", 10, 5, "['Eggs', 'butter', 'salt & pepper']"),
    ("green onion rice", 20, 30, "['scallions', 'rice', 'water']"),
    (None, 30, 10, "['flour', 'water']"),  # Food.com has one recipe with no name
]


def write_csv(path, rows):
    # Same column layout as RAW_recipes.csv (name first, extra columns ignored).
    pd.DataFrame(rows, columns=["name", "id", "minutes", "ingredients"]).to_csv(path, index=False)


def test_load_returns_normalized_sets(tmp_path):
    path = tmp_path / "raw.csv"
    write_csv(path, ROWS)
    recipes = load_recipes(path)
    assert set(recipes) == {10, 20, 30}
    assert recipes[10] == ("scrambled eggs", frozenset({"egg", "butter", "salt", "black pepper"}))
    assert recipes[20][1] == frozenset({"green onion", "rice", "water"})
    assert recipes[30][0] == ""


def test_load_without_normalization(tmp_path):
    path = tmp_path / "raw.csv"
    write_csv(path, ROWS)
    assert load_recipes(path, normalize=False)[10][1] == frozenset({"Eggs", "butter", "salt & pepper"})


def test_limit(tmp_path):
    path = tmp_path / "raw.csv"
    write_csv(path, ROWS)
    assert len(load_recipes(path, limit=2)) == 2


def test_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_recipes(tmp_path / "nope.csv")


def test_make_sample_is_small_sorted_and_repeatable(tmp_path):
    src = tmp_path / "raw.csv"
    write_csv(src, [(f"recipe {i}", i, 1, "['egg']") for i in range(50)])
    first, second = tmp_path / "sample" / "a.csv", tmp_path / "sample" / "b.csv"

    assert make_sample(src, first, n=10, seed=1) == 10
    make_sample(src, second, n=10, seed=1)

    df = pd.read_csv(first)
    assert list(df.columns) == ["id", "name", "ingredients"]
    assert len(df) == 10
    assert df["id"].is_monotonic_increasing
    assert list(df["id"]) == list(pd.read_csv(second)["id"])
    assert len(load_recipes(first)) == 10
