"""Demo API: finds recipes for what's in your fridge, on every Food.com recipe.

Two search methods return the same top 10:
  brute  - brute_force.top_k_brute (Joaquin, Track A): scores every recipe, O(n * m)
  fast   - ranked_index.RankedIndex: Joaquin's inverted index with posting lists sorted
           by rank, so it can stop early (docs/pseudocode/ranked_index.md)

Run from the project root:
    python -m uvicorn api.server:app --port 8000
With demo/dist built (npm run build), http://localhost:8000 also serves the page.
Set DEMO_N to load fewer recipes (default: all of them).
Recipes rated under MIN_RATING stars (default 3.5), or not rated at all, are left out
when data/ has the ratings file (see api/demo_data.py). MIN_RATING=0 keeps every rated recipe.
"""
import html
import json
import os
import re
import sqlite3
import statistics
import sys
import threading
import time
from collections import Counter
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from brute_force import top_k_brute  # noqa: E402

from api import demo_data  # noqa: E402
from ranked_index import RankedIndex  # noqa: E402

N = int(os.environ["DEMO_N"]) if os.environ.get("DEMO_N") else None
K = 10
MAX_K = 100
MAX_FRIDGE = 6
MIN_RATING = float(os.environ.get("MIN_RATING", "3.5"))

app = FastAPI(title="What's in My Fridge? API")
S = {"ready": False, "stage": "Starting", "error": None}


def _build():
    try:
        t0 = time.perf_counter()
        recipes, cleaner, stats, ratings = demo_data.load(N, progress=lambda m: S.update(stage=m), min_rating=MIN_RATING)
        S.update(recipes=recipes, cleaner=cleaner, stats=stats, ratings=ratings or {})
        vocab = Counter(i for _, ings in recipes.values() for i in ings)
        S["vocab"] = sorted(vocab.items(), key=lambda kv: -kv[1])
        S["stage"] = "Building the ingredient index"
        S["fast"] = RankedIndex(recipes)
        S["build_s"] = round(time.perf_counter() - t0, 1)
        S.update(ready=True, stage="Ready")
    except Exception as e:  # surface load errors in the UI instead of a dead server
        S.update(error=f"{type(e).__name__}: {e}", stage="Failed")
        raise


@app.on_event("startup")
def _startup():
    threading.Thread(target=_build, daemon=True).start()


# ---- Helpers ---------------------------------------------------------------
def _need_ready():
    if S["error"]:
        raise HTTPException(500, S["error"])
    if not S["ready"]:
        raise HTTPException(503, f"Still loading: {S['stage']}")


def _parse_fridge(items):
    known, unknown, seen = [], [], set()
    for raw in items:
        c = S["cleaner"](raw)
        if not c or c in seen:
            continue
        seen.add(c)
        (known if c in S["fast"].postings else unknown).append(c)
    if len(known) + len(unknown) > MAX_FRIDGE:
        raise HTTPException(400, f"Use at most {MAX_FRIDGE} ingredients.")
    return known, unknown


def _timed(fn, repeat):
    """Median wall time in ms over `repeat` runs, plus the last result."""
    times, out = [], None
    for _ in range(repeat):
        t = time.perf_counter()
        out = fn()
        times.append((time.perf_counter() - t) * 1000)
    return round(statistics.median(times), 3), out


def _details(ids):
    if not demo_data.DETAILS_DB.exists():
        return {}
    marks = ",".join("?" * len(ids))
    with sqlite3.connect(demo_data.DETAILS_DB) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(f"SELECT * FROM recipes WHERE id IN ({marks})", list(ids)).fetchall()
    return {r["id"]: r for r in rows}


def _json_list(text):
    try:
        out = json.loads(text or "[]")
        return [str(x) for x in out] if isinstance(out, list) else []
    except (json.JSONDecodeError, TypeError):
        return []


TIME_TAGS = [("15-minutes-or-less", "Under 15 min"), ("30-minutes-or-less", "Under 30 min"),
             ("60-minutes-or-less", "Under 1 hour"), ("4-hours-or-less", "Under 4 hours"),
             ("1-day-or-more", "A day or more")]
NICE_TAGS = {
    "easy": "Easy", "beginner-cook": "Beginner friendly", "kid-friendly": "Kid friendly",
    "vegetarian": "Vegetarian", "vegan": "Vegan", "healthy": "Healthy", "low-carb": "Low carb",
    "gluten-free": "Gluten free", "breakfast": "Breakfast", "brunch": "Brunch", "lunch": "Lunch",
    "main-dish": "Main dish", "side-dishes": "Side dish", "appetizers": "Appetizer",
    "desserts": "Dessert", "soups-stews": "Soup", "salads": "Salad", "beverages": "Drink",
    "breads": "Bread", "one-dish-meal": "One dish", "comfort-food": "Comfort food",
}


def _labels(tags_text):
    tags = set(_json_list(tags_text))
    ready = next((label for tag, label in TIME_TAGS if tag in tags), None)
    nice = [label for tag, label in NICE_TAGS.items() if tag in tags][:3]
    return ready, nice


def _servings(text):
    try:
        v = float(text)
        return int(v) if v.is_integer() else v
    except (TypeError, ValueError):
        return None


def _tidy(text):
    text = html.unescape(html.unescape(text))                    # "&amp;amp;" occurs too
    text = re.sub(r"(\d)\s*�\s*([FC])\b", r"\1°\2", text)   # "375�F" -> "375°F"
    text = text.replace("�", "")
    text = re.sub(r"\(\s+", "(", re.sub(r"\s+\)", ")", text))
    return re.sub(r"\s+", " ", text).strip()


def _sing(word):
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("oes"):
        return word[:-2]
    if word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def _have(line, fridge):
    """True if a recipe line mentions one of the fridge items, e.g. '2 large eggs' and 'egg'."""
    words = [_sing(w) for w in re.findall(r"[a-z]+", line.lower())]
    for item in fridge:
        target = [_sing(w) for w in item.split()]
        n = len(target)
        if any(words[i:i + n] == target for i in range(len(words) - n + 1)):
            return True
    return False


def _stars(rid):
    stars, reviews = S["ratings"].get(rid, (None, 0))
    return {"rating": round(stars, 2) if stars is not None else None, "reviews": reviews}


def _summary(rid, fridge, extra):
    name, ings = S["recipes"][rid]
    f = set(fridge)
    ready, tags = _labels(extra["tags"]) if extra else (None, [])
    desc = _tidy(extra["description"]) if extra else ""
    return {
        "id": int(rid), "name": _tidy(name),
        "ingredients": sorted(ings, key=lambda i: (i not in f, i)),
        "matched": sorted(ings & f), "missing": len(ings - f),
        "ready_in": ready, "tags": tags,
        "description": desc[:220] + ("…" if len(desc) > 220 else ""),
        **_stars(rid),
    }


# ---- Endpoints -------------------------------------------------------------
class SearchRequest(BaseModel):
    items: list[str]
    method: str = "fast"
    k: int = K


@app.get("/api/status")
def status():
    out = {"ready": S["ready"], "stage": S["stage"], "error": S["error"], "max_fridge": MAX_FRIDGE, "max_k": MAX_K}
    if S["ready"]:
        st = S["stats"]
        out.update(recipes=len(S["recipes"]), min_rating=st.get("min_rating"),
                   ratings_loaded=st.get("ratings_source") is not None, ratings_note=st.get("ratings_note"))
    return out


@app.get("/api/ingredients")
def ingredients(q: str = "", limit: int = 8):
    _need_ready()
    q = q.strip().lower()
    if not q:
        return [{"name": n, "recipes": c} for n, c in S["vocab"][:limit]]
    starts = sorted(((n, c) for n, c in S["vocab"] if n.startswith(q)), key=lambda nc: nc[0] != q)
    contains = [(n, c) for n, c in S["vocab"] if q in n and not n.startswith(q)]
    return [{"name": n, "recipes": c} for n, c in (starts + contains)[:limit]]


@app.get("/api/examples")
def examples():
    _need_ready()
    wanted = [["egg", "milk", "cheese"], ["chicken", "rice", "spinach"],
              ["ground beef", "onion", "tomato"], ["banana", "egg", "vanilla"],
              ["potato", "garlic", "bacon"], ["salmon", "lemon", "dill"]]
    return [f for f in wanted if all(i in S["fast"].postings for i in f)]


@app.post("/api/search")
def search(req: SearchRequest):
    _need_ready()
    if req.method not in ("brute", "fast"):
        raise HTTPException(400, "method must be 'brute' or 'fast'")
    fridge, unknown = _parse_fridge(req.items)
    k = max(1, min(req.k, MAX_K))
    out = {"fridge": fridge, "unknown": unknown, "method": req.method, "searched": len(S["recipes"])}
    if not fridge:
        return {**out, "ms": 0, "results": []}
    if req.method == "brute":
        ms, hits = _timed(lambda: top_k_brute(fridge, S["recipes"], k), 1)   # score_most_used
    else:
        ms, hits = _timed(lambda: S["fast"].top_k(fridge, k), 5)
    extra = _details([rid for rid, _, _ in hits])
    return {**out, "ms": ms, "results": [_summary(rid, fridge, extra.get(rid)) for rid, _, _ in hits]}


@app.get("/api/recipe/{rid}")
def recipe(rid: int, have: str = Query("", description="comma-separated fridge items")):
    _need_ready()
    if rid not in S["recipes"]:
        raise HTTPException(404, "Recipe not found")
    fridge = [S["cleaner"](x) for x in have.split(",") if x.strip()]
    row = _details([rid]).get(rid)
    if row is None:
        name, ings = S["recipes"][rid]
        return {"id": rid, "name": name, "description": "", "servings": None, "serving_size": "",
                "ready_in": None, "tags": [], "steps": [], **_stars(rid),
                "ingredients": [{"text": i, "have": i in fridge} for i in sorted(ings)]}
    lines = [_tidy(x) for x in _json_list(row["ingredients_raw"])] or sorted(S["recipes"][rid][1])
    ready, tags = _labels(row["tags"])
    return {
        "id": rid, "name": _tidy(row["name"]), "description": _tidy(row["description"] or ""),
        "servings": _servings(row["servings"]), "serving_size": _tidy(row["serving_size"] or ""),
        "ready_in": ready, "tags": tags, **_stars(rid),
        "ingredients": [{"text": line, "have": _have(line, fridge)} for line in lines if line],
        "steps": [s for s in (_tidy(x) for x in _json_list(row["steps"])) if s],
    }


# ---- The page -----------------------------------------------------------------
# After `npm run build` in demo/, the API also serves the finished page, so one
# address (http://localhost:8000, or a public tunnel to it) runs the whole demo.
# Mounted last, so every /api route above takes precedence.
DIST = ROOT / "demo" / "dist"
if DIST.is_dir():
    from fastapi.staticfiles import StaticFiles
    app.mount("/", StaticFiles(directory=DIST, html=True), name="page")
