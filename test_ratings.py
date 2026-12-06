import csv
import zipfile

from api import demo_data, kaggle_ratings

ROWS = [
    {"RecipeId": "38", "Name": "Berry Dessert", "AggregatedRating": "4.5", "ReviewCount": "4.0", "Description": "Long, \"quoted\"\ntext"},
    {"RecipeId": "39.0", "Name": "Biryani", "AggregatedRating": "3.0", "ReviewCount": "1"},
    {"RecipeId": "40", "Name": "Never rated", "AggregatedRating": "NA", "ReviewCount": "NA"},
    {"RecipeId": "41", "Name": "Blank", "AggregatedRating": "", "ReviewCount": ""},
]


def _write_csv(path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["RecipeId", "Name", "AggregatedRating", "ReviewCount", "Description"])
        w.writeheader()
        w.writerows(ROWS)


def test_reads_csv_skips_unrated_and_caches(tmp_path, monkeypatch):
    src = tmp_path / "recipes.csv"
    _write_csv(src)
    monkeypatch.setenv("RATINGS_FILE", str(src))
    monkeypatch.setattr(demo_data, "RATINGS_CACHE", tmp_path / "cache.json")

    ratings, name, note = demo_data.load_ratings()
    assert name == "recipes.csv" and note is None
    assert ratings == {38: (4.5, 4), 39: (3.0, 1)}
    assert (tmp_path / "cache.json").exists()
    assert demo_data.load_ratings()[0] == ratings          # second call comes from the cache


def test_reads_recipes_csv_inside_kaggle_archive(tmp_path, monkeypatch):
    _write_csv(tmp_path / "recipes.csv")
    (tmp_path / "reviews.csv").write_text("ReviewId,RecipeId,Rating\n1,38,5\n", encoding="utf-8")
    archive = tmp_path / "archive.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.write(tmp_path / "reviews.csv", "reviews.csv")   # listed first on purpose
        z.write(tmp_path / "recipes.csv", "recipes.csv")
    monkeypatch.setenv("RATINGS_FILE", str(archive))
    monkeypatch.setattr(demo_data, "RATINGS_CACHE", tmp_path / "cache.json")
    assert demo_data.load_ratings()[0] == {38: (4.5, 4), 39: (3.0, 1)}


def test_missing_ratings_file_is_explained(tmp_path, monkeypatch):
    monkeypatch.setenv("RATINGS_FILE", str(tmp_path / "missing.csv"))
    ratings, name, note = demo_data.load_ratings()
    assert ratings is None and name is None and "missing.csv" in note


def test_kaggle_download_failure_is_explained(tmp_path, monkeypatch):
    monkeypatch.delenv("RATINGS_FILE", raising=False)
    monkeypatch.setattr(demo_data, "RATINGS_CANDIDATES", [tmp_path / "recipes.csv"])
    monkeypatch.setattr(demo_data, "ROOT", tmp_path)

    def refuse(dest, progress):
        raise RuntimeError("Kaggle asked for a sign-in")
    monkeypatch.setattr(kaggle_ratings, "download", refuse)
    assert demo_data.load_ratings() == (None, None, "Kaggle asked for a sign-in")


def test_kaggle_download_can_be_turned_off(tmp_path, monkeypatch):
    monkeypatch.delenv("RATINGS_FILE", raising=False)
    monkeypatch.setenv("KAGGLE_DOWNLOAD", "0")
    monkeypatch.setattr(demo_data, "RATINGS_CANDIDATES", [tmp_path / "recipes.csv"])
    assert "turned off" in demo_data.load_ratings()[2]


def test_credentials_are_not_sent_to_the_storage_redirect():
    import urllib.request
    req = urllib.request.Request("https://www.kaggle.com/api/v1/datasets/download/x/y/recipes.csv")
    req.add_header("Authorization", "Bearer secret")
    handler = kaggle_ratings._DropAuthOnRedirect()
    other = handler.redirect_request(req, None, 302, "Found", {}, "https://storage.googleapis.com/bucket/recipes.csv.zip")
    same = handler.redirect_request(req, None, 302, "Found", {}, "https://www.kaggle.com/other")
    assert not other.has_header("Authorization")
    assert same.has_header("Authorization")
