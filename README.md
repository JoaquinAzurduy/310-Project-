# What's in My Fridge?

CSCE 310 project - recipe matching using similarity search and set cover.

Joaquin, Rohan, Sarah, Henry

Given 3-4 ingredients in your fridge, find the recipes that match best. We compare:

- brute force vs inverted index
- Jaccard brute force vs MinHash/LSH
- exact vs greedy set cover (meal planning)

Data: Food.com recipes dataset (Kaggle). The full file goes in `data/` and is not committed; a 1K-recipe sample is in `data/sample/`. Download steps: [data/README.md](data/README.md).

Tasks and deadlines are in the Issues and Milestones tabs.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
```

## Track A: exact matching (Joaquin)

| File | What it does |
|---|---|
| `data_loader.py` | `load_recipes()` returns `{id: (name, frozenset_of_ingredients)}` with normalized names. Uses the full dataset if present, otherwise the 1K sample |
| `normalize.py` | Ingredient normalization. Run fridge input through `normalize_ingredients()` too |
| `scoring.py` | Three definitions of "best": `most_used`, `fewest_missing`, `weighted` |
| `brute_force.py` | `top_k_brute(fridge, recipes, k, score)`: scans every recipe |
| `inverted_index.py` | `InvertedIndex(recipes).top_k(fridge, k, score)`: scans only recipes that contain a fridge item |

Try it:

```bash
python inverted_index.py chicken rice broccoli
```

Pseudocode, complexity, and why the index beats brute force: [docs/pseudocode/track_a.md](docs/pseudocode/track_a.md).

## Benchmarks (#23)

`benchmark.py` times any search method on databases of 1K → 200K recipes and writes a CSV to `benchmarks/results/`. To time your own method, write a setup function that builds what it needs and returns a query function; the top of `benchmark.py` shows how, including Rohan's LSH.

```bash
python benchmark.py --sizes 1000 10000 100000 --repeats 3
```

## Synthetic data (#25)

The real dataset stops at 231,637 recipes. `synthetic.py` makes bigger fake databases (500K, 1M, ...) in the same format as `load_recipes()`. Each ingredient appears in the same share of fake recipes as of real ones, so salt is in about half of them and rare spices stay rare.

```python
from synthetic import make_synthetic
recipes = make_synthetic(1_000_000)
```

```bash
python synthetic.py 1000000   # generate and compare with the real data
```

## Experiment: brute force vs inverted index (#28)

```bash
python experiment_brute_vs_index.py   # about 2 minutes; --quick for a short run
```

Writes `benchmarks/results/brute_vs_index.csv` (real data, 1K → 200K), `brute_vs_index_synthetic.csv` (fake data, 1K → 1M) and `brute_vs_index_summary.md`. What the numbers mean: [docs/pseudocode/track_a.md](docs/pseudocode/track_a.md#results-28).

## Plots (#24)

`plot_results.py` turns benchmark CSVs into log-log runtime charts: time per search on the left, one-time build cost on the right, and a dashed slope-1 line showing what linear growth looks like. Each method keeps the same color in every chart.

```bash
python plot_results.py                                      # Track A figures in benchmarks/results/
python plot_results.py a.csv b.csv --out combined.png --title "..."   # any CSVs, e.g. with LSH
```

![Brute force vs inverted index on the real data](benchmarks/results/brute_vs_index.png)

## Ranked index: exact top-k that stops early (Henry)

`ranked_index.py` extends `InvertedIndex` with posting lists sorted by how `most_used` ranks
recipes, so a query reads them only until it has the top k instead of scoring every
candidate. `RankedIndex(recipes).top_k(fridge, k)` has the same contract as `top_k_brute` and
returns identical results (`test_ranked_index.py`; other scoring rules fall back to the plain
index). Pseudocode, correctness and complexity: [docs/pseudocode/ranked_index.md](docs/pseudocode/ranked_index.md).

```bash
python ranked_index.py chicken rice broccoli
python experiment_ranked_index.py   # all three exact methods on the benchmark setup (#23)
```

![Exact top-10 search on the real data](benchmarks/results/ranked_index.png)

## Demo (Henry)

A customer-facing recipe finder in `demo/` (React) with a Python API in `api/` that runs every
search method on the same recipes: `top_k_brute`, `InvertedIndex` and `RankedIndex` (same top k),
Jaccard brute force and MinHash + LSH (Rohan), and set cover once `set_cover.py` is in (Sarah).
Setup, star-rating filter and the public link for presenting: [demo/README.md](demo/README.md).

## Every search method in one figure (#31)

```bash
python experiment_combined.py   # needs Rohan's jaccard_brute.py, minhash.py, lsh.py (about 2 minutes)
```

![Every search method on the real data](benchmarks/results/combined.png)

At 200K recipes (full table: `benchmarks/results/combined_summary.md`):

- **MinHash LSH is by far the fastest search** (0.23 ms) and grows more slowly than linear (slope 0.5), but it is approximate: it finds 45% of the exact Jaccard top 10, and on small databases many fridges get no result.
- **The inverted index** (26 ms) beats **brute force** (35 ms); both are exact and linear.
- **Jaccard brute force** (103 ms) is the slowest because it computes a full set similarity with every recipe and sorts all of them.
- **Building LSH is expensive** (5.1 s vs 98 ms for the index), so it only pays off for many searches.
