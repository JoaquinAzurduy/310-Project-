"""Demo API: the two algorithms behind a small web page.

  brute  - fridge.brute_force_top_k (Algorithm 1): checks every recipe
  lsh    - fridge.LSHIndex (Algorithms 2-3): MinHash + LSH, re-scores only candidates

Both search recipes_rated_3_5.csv (only recipes rated 3.5 stars or higher). Run from code/:
    python -m uvicorn demo.server:app --port 8000
and open http://localhost:8000, which serves the built page in demo/dist.
"""
import ast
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

from fridge import LSHIndex, brute_force_top_k, load_recipes  # noqa: E402
from fridge.data import CACHE_DIR, DATA_FILE, csv_rows  # noqa: E402

DETAILS_DB = CACHE_DIR / "recipe_details.sqlite"     # recipe text for the recipe view; rebuilt if deleted
MAX_K, MAX_FRIDGE = 100, 6

app = FastAPI(title="What's in My Fridge? API")
S = {"ready": False, "stage": "Starting", "error": None}


# ---- Startup ------------------------------------------------------------------------
def _build_details(path):
    """Copies the text the recipe view needs (steps, description, ...) into SQLite once.

    It comes from the same file the search uses, recipes_rated_3_5.csv.
    """
    CACHE_DIR.mkdir(exist_ok=True)
    tmp = DETAILS_DB.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    db.execute("CREATE TABLE recipes (id INTEGER PRIMARY KEY, name TEXT, minutes TEXT, tags TEXT, "
               "description TEXT, steps TEXT, ingredients TEXT, servings TEXT)")
    batch = []
    for row in csv_rows(path):
        try:
            rid = int(row["id"])
        except (KeyError, ValueError):
            continue
        batch.append((rid, row.get("name", ""), row.get("minutes", ""), row.get("tags", ""),
                      row.get("description", ""), row.get("steps", ""), row.get("ingredients", ""),
                      row.get("servings", "")))
        if len(batch) >= 5000:
            db.executemany("INSERT OR IGNORE INTO recipes VALUES (?, ?, ?, ?, ?, ?, ?, ?)", batch)
            batch = []
    db.executemany("INSERT OR IGNORE INTO recipes VALUES (?, ?, ?, ?, ?, ?, ?, ?)", batch)
    db.commit()
    db.close()
    os.replace(tmp, DETAILS_DB)


def _build():
    try:
        t0 = time.perf_counter()
        S["stage"] = "Reading recipes and star ratings"
        recipes, norm = load_recipes()
        if not DETAILS_DB.exists():
            S["stage"] = "Saving recipe text for the recipe view (first start only)"
            _build_details(DATA_FILE)
        S["stage"] = "Building the MinHash + LSH index"
        t = time.perf_counter()
        index = LSHIndex(recipes)
        S.update(recipes=recipes, norm=norm, index=index, lsh_build_s=round(time.perf_counter() - t, 2),
                 vocab=Counter(i for r in recipes.values() for i in r.ingredients).most_common())
        S.update(ready=True, stage="Ready", load_s=round(time.perf_counter() - t0, 1))
    except Exception as e:  # show load errors in the page instead of a dead server
        S.update(error=f"{type(e).__name__}: {e}", stage="Failed")
        raise


@app.on_event("startup")
def _startup():
    threading.Thread(target=_build, daemon=True).start()


def _need_ready():
    if S["error"]:
        raise HTTPException(500, S["error"])
    if not S["ready"]:
        raise HTTPException(503, f"Still loading: {S['stage']}")


# ---- Helpers --------------------------------------------------------------------------
def _timed(fn, repeat):
    times, out = [], None
    for _ in range(repeat):
        t = time.perf_counter()
        out = fn()
        times.append((time.perf_counter() - t) * 1000)
    return round(statistics.median(times), 3), out


def _list(text):
    try:
        out = ast.literal_eval(text or "[]")
        return [str(x) for x in out] if isinstance(out, list) else []
    except (ValueError, SyntaxError):
        return []


def _details(ids):
    if not ids or not DETAILS_DB.exists():
        return {}
    with sqlite3.connect(DETAILS_DB) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(f"SELECT * FROM recipes WHERE id IN ({','.join('?' * len(ids))})", list(ids)).fetchall()
    return {r["id"]: r for r in rows}


def _title(name):
    return re.sub(r"\s+", " ", name).strip().title() or "Recipe"


TAGS = {"easy": "Easy", "vegetarian": "Vegetarian", "vegan": "Vegan", "healthy": "Healthy",
        "low-carb": "Low carb", "breakfast": "Breakfast", "main-dish": "Main dish", "desserts": "Dessert",
        "side-dishes": "Side dish", "soups-stews": "Soup", "salads": "Salad", "beginner-cook": "Beginner friendly"}


def _ready_in(minutes):
    try:
        m = int(float(minutes))
    except (TypeError, ValueError):
        return None
    if m <= 0 or m > 24 * 60:
        return None
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60} min" if m % 60 else f"{m // 60} h"


def _summary(rid, fridge, score, extra):
    r = S["recipes"][rid]
    have = sorted(r.ingredients & fridge)
    desc = re.sub(r"\s+", " ", extra["description"] or "").strip() if extra else ""
    tags = set(_list(extra["tags"])) if extra else set()
    return {"id": rid, "name": _title(r.name), "score": round(score, 4), "rating": round(r.rating, 2),
            "reviews": r.reviews, "matched": have, "missing": len(r.ingredients) - len(have),
            "ingredients": sorted(r.ingredients, key=lambda i: (i not in fridge, i)),
            "ready_in": _ready_in(extra["minutes"]) if extra else None,
            "tags": [label for tag, label in TAGS.items() if tag in tags][:3],
            "description": desc[:220] + ("…" if len(desc) > 220 else "")}


# ---- Endpoints ------------------------------------------------------------------------
class SearchRequest(BaseModel):
    items: list[str]
    method: str = "lsh"
    k: int = 10


@app.get("/api/status")
def status():
    out = {"ready": S["ready"], "stage": S["stage"], "error": S["error"], "max_fridge": MAX_FRIDGE,
           "max_k": MAX_K}
    if S["ready"]:
        idx = S["index"]
        out.update(recipes=len(S["recipes"]), bands=idx.bands, rows=idx.rows,
                   hashes=idx.bands * idx.rows, lsh_build_s=S["lsh_build_s"])
    return out


@app.get("/api/ingredients")
def ingredients(q: str = "", limit: int = 8):
    _need_ready()
    q = q.strip().lower()
    vocab = S["vocab"]
    if not q:
        return [{"name": n, "recipes": c} for n, c in vocab[:limit]]
    starts = sorted(((n, c) for n, c in vocab if n.startswith(q)), key=lambda nc: nc[0] != q)
    contains = [(n, c) for n, c in vocab if q in n and not n.startswith(q)]
    return [{"name": n, "recipes": c} for n, c in (starts + contains)[:limit]]


@app.get("/api/examples")
def examples():
    _need_ready()
    known = {n for n, _ in S["vocab"]}
    wanted = [["egg", "milk", "cheddar cheese"], ["chicken breast", "rice", "broccoli"],
              ["ground beef", "onion", "tomato"], ["banana", "egg", "vanilla"],
              ["potato", "garlic", "bacon"], ["spinach", "feta cheese", "egg"]]
    return [f for f in wanted if all(i in known for i in f)]


@app.post("/api/search")
def search(req: SearchRequest):
    _need_ready()
    if req.method not in ("brute", "lsh"):
        raise HTTPException(400, "method must be 'brute' or 'lsh'")
    norm, recipes, index = S["norm"], S["recipes"], S["index"]
    fridge = norm.fridge(req.items)
    if len(fridge) > MAX_FRIDGE:
        raise HTTPException(400, f"Use at most {MAX_FRIDGE} ingredients.")
    known = {n for n, _ in S["vocab"][:50_000]}
    unknown = sorted(i for i in fridge if i not in known)
    k = max(1, min(req.k, MAX_K))
    out = {"fridge": sorted(fridge), "unknown": unknown, "method": req.method, "searched": len(recipes)}
    if not fridge:
        return {**out, "ms": 0, "results": [], "steps": {}}
    if req.method == "brute":
        ms, hits = _timed(lambda: brute_force_top_k(fridge, recipes, k), 1)
        steps = {"checked": len(recipes), "lookups": len(recipes) * len(fridge)}
    else:
        ms, (hits, cands) = _timed(lambda: index.top_k(fridge, k, with_stats=True), 3)
        sig = index.hasher.signature(fridge)
        steps = {"hashes": index.bands * index.rows, "bands": index.bands, "rows": index.rows,
                 "signature": [int(x) for x in sig[:6]], "candidates": cands, "indexed": index.indexed}
    extra = _details([rid for rid, _ in hits])
    return {**out, "ms": ms, "steps": steps,
            "results": [_summary(rid, fridge, score, extra.get(rid)) for rid, score in hits]}


@app.get("/api/recipe/{rid}")
def recipe(rid: int, have: str = Query("", description="comma-separated fridge items")):
    _need_ready()
    if rid not in S["recipes"]:
        raise HTTPException(404, "Recipe not found")
    r = S["recipes"][rid]
    fridge = S["norm"].fridge(have.split(","))
    row = _details([rid]).get(rid)
    lines = _list(row["ingredients"]) if row else sorted(r.ingredients)
    tags = set(_list(row["tags"])) if row else set()
    try:
        servings = int(float(row["servings"])) if row and row["servings"] else None
    except ValueError:
        servings = None
    return {
        "id": rid, "name": _title(r.name), "rating": round(r.rating, 2) if r.rating is not None else None,
        "reviews": r.reviews, "description": re.sub(r"\s+", " ", row["description"] or "").strip() if row else "",
        "servings": servings, "serving_size": "", "ready_in": _ready_in(row["minutes"]) if row else None,
        "tags": [label for tag, label in TAGS.items() if tag in tags][:4],
        "ingredients": [{"text": line, "have": S["norm"](line) in fridge} for line in lines],
        "steps": [s.strip().capitalize() for s in _list(row["steps"])] if row else [],
    }


# The built page, mounted last so the /api routes above take precedence.
DIST = Path(__file__).resolve().parent / "dist"
if DIST.is_dir():
    from fastapi.staticfiles import StaticFiles
    app.mount("/", StaticFiles(directory=DIST, html=True), name="page")
