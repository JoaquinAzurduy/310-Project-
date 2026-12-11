# What's in My Fridge? Code

CSCE 310 final project: **[Group name]**. Members: Joaquin [Last], Rohan [Last], Sarah [Last] and Henry [Last].

Given the 3–4 ingredients in a fridge, find the k recipes with the highest Jaccard similarity.
There are two solutions, each with a different design strategy, and the project compares them:

| | Algorithm | Strategy | Code |
|---|---|---|---|
| 1 | Brute force top-k | Brute force (exhaustive search) | `fridge/brute_force.py` |
| 2–4 | MinHash signatures + LSH banding | Space-and-time tradeoff (hashing, preprocessing) | `fridge/lsh.py` |

Both score recipes the same way (`fridge/common.py: jaccard`). The code's `# line N` comments refer
to the pseudocode in the report (Algorithms 1–4).

## Setup

Python 3.10 or newer (tested on 3.14).

```
cd code
python -m pip install -r requirements.txt
```

## Data

One file, `recipes_rated_3_5.csv`, in this folder: the 215,240 Food.com recipes rated 3.5 stars or
higher, one row each, with all their information (name, minutes, tags, steps, description,
ingredients, rating, review count, servings). The column `ingredients_clean` holds the names the
algorithms search: normalized ("Large Eggs" → egg), with pantry staples (salt, oil, flour, sugar, ...)
removed.

If you only have `recipes_rated_3_5.csv.zip` (as in our GitHub repo, where the 300 MB file is too big
to store unzipped), unzip it into this folder first. PowerShell, from `code/`:
`Expand-Archive recipes_rated_3_5.csv.zip -DestinationPath .`

It was made from two Kaggle datasets: recipes from "Food.com Recipes and Interactions" (Majumder et
al., 2019) and star ratings from "Food.com - Recipes and Reviews" (CC0), joined on the recipe id.
Recipes rated under 3.5 stars or not rated at all were left out.

The first load takes about 10 seconds and saves a cache in the system's temp folder
(`whats_in_my_fridge/`), so later loads take under a second.

## Run it

All commands run from `code/`.

**Find recipes (command line)**, both algorithms side by side:

```
python find_recipes.py egg milk "cheddar cheese"
python find_recipes.py spinach "feta cheese" egg --method lsh -k 5
```

Options: `--method both|brute|lsh`, `-k`, `--bands` and `--hashes` (LSH settings, default
42 bands × 3 rows = 126 hash functions).

**Tests** (10 tests: hand-worked answers, edge cases, an independent reference, brute force vs LSH,
and the data file):

```
python -m pytest -q
```

**Demo** (the live demo in our video): a web page and the small API behind it, both in `demo/`.

```
python -m uvicorn demo.server:app --port 8000
```

Open http://localhost:8000. The built page is in `demo/dist`. To rebuild it after changing the page
(needs Node.js 20+): `cd demo`, `npm install`, `npm run build`. `npm run dev` serves the page at
http://localhost:5173 with hot reload and forwards `/api` to port 8000.

## Timing scripts

The timing scripts produce every number and plot in the report and slides. They sit in the
`experiments/` folder next to `submission/` (not inside `code/`), and they import the algorithms
from `code/fridge/`. Run them from the folder that holds `submission/` and `experiments/`:

```
python experiments/run_timing.py      # about 10 minutes; writes results/timing.csv
python experiments/plot_results.py    # writes the 3 plots and results/summary.md
```

| Script | What it does |
|---|---|
| `experiments/run_timing.py` | Times brute force and LSH on n = 5,000 to 215,240 recipes, with the same 20 three-item fridges at every size, k = 10; each search is run 5 times and the median kept; also times the LSH build and counts candidates |
| `experiments/plot_results.py` | Reads `results/timing.csv` and draws `query_time.png`, `query_time_loglog.png` (with the log-log slopes) and `build_time.png`, and writes `results/summary.md` |
| `experiments/common.py` | Shared setup: the seed (310), the sizes, the fridges, and the timer (median of runs, garbage collection paused) |

Results from our run are in `results/` (next to `experiments/`).

## Files

```
recipes_rated_3_5.csv  the data
fridge/                the algorithms
  data.py              loads the data; normalizes fridge items the same way
  common.py            Jaccard similarity, top-k heap
  brute_force.py       Algorithm 1
  lsh.py               Algorithms 2-4: MinHasher, LSHIndex (build + query), candidate probability
find_recipes.py        command-line program
tests/                 pytest tests
demo/                  demo: server.py (FastAPI) and the page (React + Vite + Tailwind; dist = built page)
```
