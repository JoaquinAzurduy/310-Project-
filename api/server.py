"""Demo API: runs the team's matching code on real recipes for the React demo.

Run from the project root:
    python -m uvicorn api.server:app --port 8000
Set DEMO_N to change how many recipes are loaded (default 50000).
"""
import heapq
import os
import statistics
import sys
import threading
import time
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from combination_index import CombinationIndex, brute_force  # noqa: E402
from jaccard_brute import nearest_recipes as jaccard_brute_force  # noqa: E402
from minhash_lsh import MinHashLSH  # noqa: E402

from api import demo_data  # noqa: E402

N = int(os.environ.get("DEMO_N", "50000"))
K = 10
MAX_FRIDGE = 4
MAX_COVER_FRIDGE = 8
LSH_SETTINGS = {"40x3": (120, 40), "20x2": (40, 20), "32x2": (64, 32), "64x2": (128, 64)}

app = FastAPI(title="What's in My Fridge? demo API")
S = {"ready": False, "stage": "Starting", "error": None}


# ---- Inverted index (Track A baseline; swap in Joaquin's module when merged) ----
class InvertedIndex:
    def __init__(self, recipes):
        self.recipes = recipes
        self.postings = defaultdict(list)
        for rid, (_, ings) in recipes.items():
            for i in ings:
                self.postings[i].append(rid)

    def nearest_recipes(self, fridge, k=K):
        """Same ranking as brute force, but only touches recipes sharing a fridge item."""
        overlap = Counter()
        for item in fridge:
            for rid in self.postings.get(item, ()):
                overlap[rid] += 1
        best = heapq.nsmallest(k, ((-ov, len(self.recipes[rid][1]), rid) for rid, ov in overlap.items()))
        return [(rid, self.recipes[rid][0], -neg) for neg, _, rid in best]

    def touching(self, fridge):
        return {rid for item in fridge for rid in self.postings.get(item, ())}


def _build():
    try:
        t0 = time.perf_counter()
        recipes, cleaner, stats = demo_data.load(N, progress=lambda m: S.update(stage=m))
        S.update(recipes=recipes, cleaner=cleaner, stats=stats)
        vocab = Counter(i for _, ings in recipes.values() for i in ings)
        S["vocab"] = sorted(vocab.items(), key=lambda kv: -kv[1])
        builds = {}

        S["stage"] = "Building inverted index"
        t = time.perf_counter()
        S["inverted"] = InvertedIndex(recipes)
        builds["inverted_index_s"] = round(time.perf_counter() - t, 2)

        S["stage"] = "Building combination index"
        t = time.perf_counter()
        S["combo"] = CombinationIndex(max_fridge=MAX_FRIDGE, k=K).build(recipes)
        builds["combination_index_s"] = round(time.perf_counter() - t, 2)
        builds["combination_keys"] = len(S["combo"].index)

        S["lsh"] = {}
        for name, (perm, bands) in LSH_SETTINGS.items():
            S["stage"] = f"Building MinHash/LSH ({name.replace('x', ' bands × ')} rows)"
            t = time.perf_counter()
            S["lsh"][name] = MinHashLSH(perm, bands).index(recipes)
            builds[f"lsh_{name}_s"] = round(time.perf_counter() - t, 2)

        builds["total_s"] = round(time.perf_counter() - t0, 1)
        stats["builds"] = builds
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


def _parse_fridge(items, limit):
    vocab = S["combo"].vocab
    known, unknown, seen = [], [], set()
    for raw in items:
        c = S["cleaner"](raw)
        if not c or c in seen:
            continue
        seen.add(c)
        (known if c in vocab else unknown).append(c)
    if len(known) + len(unknown) > limit:
        raise HTTPException(400, f"Use at most {limit} ingredients here.")
    return known, unknown


def _recipe(rid, fridge, score):
    name, ings = S["recipes"][rid]
    f = set(fridge)
    return {
        "id": int(rid), "name": name, "score": round(float(score), 4),
        "ingredients": sorted(ings, key=lambda i: (i not in f, i)),
        "matched": sorted(ings & f), "missing": len(ings - f),
    }


def _timed(fn, repeat):
    """Median wall time in ms over `repeat` runs, plus the last result."""
    times, out = [], None
    for _ in range(repeat):
        t = time.perf_counter()
        out = fn()
        times.append((time.perf_counter() - t) * 1000)
    return round(statistics.median(times), 4), out


# ---- Endpoints -------------------------------------------------------------
class FridgeRequest(BaseModel):
    items: list[str]
    k: int = K
    setting: str = "32x2"


@app.get("/api/status")
def status():
    out = {"ready": S["ready"], "stage": S["stage"], "error": S["error"], "n": N}
    if S["ready"]:
        out["recipes"] = len(S["recipes"])
    return out


@app.get("/api/stats")
def stats():
    _need_ready()
    return S["stats"]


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
    vocab = S["combo"].vocab
    wanted = [["egg", "milk", "cheese"], ["chicken", "rice", "spinach"],
              ["ground beef", "onion", "tomato"], ["banana", "egg", "vanilla"],
              ["potato", "garlic", "bacon"], ["salmon", "lemon", "dill"]]
    return [f for f in wanted if all(i in vocab for i in f)]


@app.post("/api/match")
def match(req: FridgeRequest):
    _need_ready()
    fridge, unknown = _parse_fridge(req.items, MAX_FRIDGE)
    k = max(1, min(req.k, K))
    if not fridge:
        return {"fridge": [], "unknown": unknown, "methods": [], "results": [], "identical": True}
    runs = [
        ("brute", "Brute force", "O(n · m)", lambda: brute_force(fridge, S["recipes"], k), 3),
        ("inverted", "Inverted index", "O(total list length)", lambda: S["inverted"].nearest_recipes(fridge, k), 5),
        ("combo", "Combination index", "O(2^|F| · k log k)", lambda: S["combo"].nearest_recipes(fridge, k), 25),
    ]
    methods, outs = [], {}
    for key, name, cx, fn, rep in runs:
        ms, out = _timed(fn, rep)
        outs[key] = out
        methods.append({"key": key, "name": name, "complexity": cx, "ms": ms})
    ids = {key: [r[0] for r in out] for key, out in outs.items()}
    identical = ids["brute"] == ids["inverted"] == ids["combo"]
    return {
        "fridge": fridge, "unknown": unknown, "methods": methods, "identical": identical,
        "touched": len(S["inverted"].touching(fridge)), "n": len(S["recipes"]),
        "results": [_recipe(rid, fridge, ov) for rid, _, ov in outs["combo"]],
    }


@app.post("/api/similar")
def similar(req: FridgeRequest):
    _need_ready()
    if req.setting not in S["lsh"]:
        raise HTTPException(400, f"Unknown LSH setting {req.setting}")
    fridge, unknown = _parse_fridge(req.items, MAX_FRIDGE)
    k = max(1, min(req.k, K))
    if not fridge:
        return {"fridge": [], "unknown": unknown}
    lsh = S["lsh"][req.setting]
    exact_ms, exact = _timed(lambda: jaccard_brute_force(fridge, S["recipes"], k), 3)
    lsh_ms, approx = _timed(lambda: lsh.nearest_recipes(fridge, k), 5)
    kth = exact[-1][2] if exact else 0
    hits = min(sum(1 for r in approx if r[2] >= kth - 1e-12), len(exact))
    exact_ids = {r[0] for r in exact}
    return {
        "fridge": fridge, "unknown": unknown, "setting": req.setting,
        "bands": lsh.bands, "rows": lsh.rows, "threshold": round(lsh.threshold(), 3),
        "candidates": len(lsh.candidates(fridge)), "n": len(S["recipes"]),
        "recall": round(hits / len(exact), 3) if exact else 1.0,
        "exact": {"ms": exact_ms, "results": [_recipe(r, fridge, s) for r, _, s in exact]},
        "lsh": {"ms": lsh_ms, "results": [dict(_recipe(r, fridge, s), in_exact=r in exact_ids) for r, _, s in approx]},
        "speedup": round(exact_ms / lsh_ms, 1) if lsh_ms else None,
    }


def _greedy_cover(fridge, candidates):
    uncovered, chosen, recipes = set(fridge), [], S["recipes"]
    while uncovered:
        best = min(candidates, key=lambda r: (-len(recipes[r][1] & uncovered), len(recipes[r][1]), r), default=None)
        if best is None or not recipes[best][1] & uncovered:
            break
        chosen.append((best, sorted(recipes[best][1] & uncovered)))
        uncovered -= recipes[best][1]
    return chosen


def _exact_cover(fridge, candidates):
    """Smallest cover. Only each recipe's overlap with F matters, so search over the
    distinct non-dominated overlaps: exponential in |F|, not in n."""
    recipes, f = S["recipes"], frozenset(fridge)
    rep = {}
    for r in candidates:
        p = recipes[r][1] & f
        if p not in rep or (len(recipes[r][1]), r) < (len(recipes[rep[p]][1]), rep[p]):
            rep[p] = r
    projections = [p for p in rep if not any(p < q for q in rep)]
    target = frozenset().union(*projections) if projections else frozenset()
    checked = 0
    for size in range(1, len(projections) + 1):
        for combo in combinations(sorted(projections, key=lambda p: (-len(p), sorted(p))), size):
            checked += 1
            if frozenset().union(*combo) == target:
                return [(rep[p], sorted(p)) for p in combo], checked, len(projections)
    return [], checked, len(projections)


@app.post("/api/cover")
def cover(req: FridgeRequest):
    _need_ready()
    fridge, unknown = _parse_fridge(req.items, MAX_COVER_FRIDGE)
    if not fridge:
        return {"fridge": [], "unknown": unknown}
    candidates = list(S["inverted"].touching(fridge))
    greedy_ms, greedy = _timed(lambda: _greedy_cover(fridge, candidates), 3)
    exact_ms, (exact, checked, distinct) = _timed(lambda: _exact_cover(fridge, candidates), 3)
    covered = set().union(*(S["recipes"][r][1] for r in candidates)) & set(fridge) if candidates else set()

    def pack(chosen):
        return [dict(_recipe(r, fridge, len(c)), covers=c) for r, c in chosen]

    return {
        "fridge": fridge, "unknown": unknown, "uncoverable": sorted(set(fridge) - covered),
        "candidates": len(candidates), "n": len(S["recipes"]),
        "greedy": {"ms": greedy_ms, "recipes": pack(greedy)},
        "exact": {"ms": exact_ms, "recipes": pack(exact), "subsets_checked": checked, "distinct_overlaps": distinct},
    }
