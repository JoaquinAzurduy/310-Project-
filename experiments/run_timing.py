"""Times brute force and LSH on increasing collection sizes (same fridges at every size).

Run from the 310-project folder:   python experiments/run_timing.py           (all recipes, about 10 minutes)
Writes results/timing.csv; then run experiments/plot_results.py for the figures.
"""
import argparse
import csv
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]                     # the 310-project folder
sys.path[:0] = [str(HERE), str(HERE / "submission" / "code")]   # experiments/ and the fridge package

from experiments.common import K, RESULTS, SIZES, setup, subset, timed  # noqa: E402
from fridge import LSHIndex, brute_force_top_k  # noqa: E402

QUERY_REPEATS = 5      # each query is run this many times and the median is kept
BUILD_REPEATS = 3


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args = ap.parse_args()

    recipes, ids, fridges = setup()
    sizes = sorted({min(n or len(ids), len(ids)) for n in SIZES})
    RESULTS.mkdir(exist_ok=True)
    out = RESULTS / "timing.csv"
    fields = ["n", "brute_ms", "brute_ms_sd", "lsh_ms", "lsh_ms_sd", "speedup",
              "lsh_build_s", "candidates"]
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for n in sizes:
            col = subset(recipes, ids, n)
            build_s, index = timed(lambda: LSHIndex(col), BUILD_REPEATS)
            brute, lsh, cands = [], [], []
            for fridge in fridges:
                tb, _ = timed(lambda: brute_force_top_k(fridge, col, K), QUERY_REPEATS)
                tl, (_, c) = timed(lambda: index.top_k(fridge, K, with_stats=True), QUERY_REPEATS)
                brute.append(tb * 1000)
                lsh.append(tl * 1000)
                cands.append(c)
            row = {
                "n": n,
                "brute_ms": round(statistics.mean(brute), 3), "brute_ms_sd": round(statistics.stdev(brute), 3),
                "lsh_ms": round(statistics.mean(lsh), 4), "lsh_ms_sd": round(statistics.stdev(lsh), 4),
                "speedup": round(statistics.mean(brute) / statistics.mean(lsh), 1),
                "lsh_build_s": round(build_s, 3),
                "candidates": round(statistics.mean(cands), 1),
            }
            w.writerow(row)
            f.flush()
            print(row, flush=True)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
