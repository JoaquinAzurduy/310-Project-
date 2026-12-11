"""Figures and a summary table from results/timing.csv.

Run from the 310-project folder:   python experiments/plot_results.py
Writes results/query_time.png, results/query_time_loglog.png, results/build_time.png,
results/speedup.png, results/time_comparison.png and results/summary.md.
"""
import csv
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RESULTS = Path(__file__).resolve().parents[1] / "results"     # 310-project/results
BRUTE, LSH, GRID, INK = "#37474F", "#2E7D32", "#E0E0E0", "#212121"
plt.rcParams.update({"font.size": 11, "axes.edgecolor": "#9E9E9E", "axes.labelcolor": INK,
                     "xtick.color": INK, "ytick.color": INK, "axes.spines.top": False,
                     "axes.spines.right": False, "savefig.dpi": 200, "savefig.bbox": "tight"})


def read(name):
    with open(RESULTS / name) as f:
        return [{k: float(v) for k, v in row.items()} for row in csv.DictReader(f)]


def statistics_mean(xs):
    return sum(xs) / len(xs)


def slope(xs, ys):
    """Least-squares slope of log(y) against log(x): about 1 for linear growth."""
    lx, ly = [math.log(x) for x in xs], [math.log(y) for y in ys]
    mx, my = sum(lx) / len(lx), sum(ly) / len(ly)
    return sum((a - mx) * (b - my) for a, b in zip(lx, ly)) / sum((a - mx) ** 2 for a in lx)


def through_origin(xs, ys):
    """c minimizing the squared error of y = c * x (the Θ(n) model)."""
    return sum(x * y for x, y in zip(xs, ys)) / sum(x * x for x in xs)


def main():
    rows = read("timing.csv")
    n = [r["n"] for r in rows]
    kn = [x / 1000 for x in n]
    b, bsd = [r["brute_ms"] for r in rows], [r["brute_ms_sd"] for r in rows]
    l, lsd = [r["lsh_ms"] for r in rows], [r["lsh_ms_sd"] for r in rows]
    cb, cl = through_origin(n, b), through_origin(n, l)

    # 1. Query time vs n, linear axes, with the fitted c * n lines from the analysis.
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.errorbar(kn, b, yerr=bsd, fmt="o", color=BRUTE, capsize=3, label="Brute force (measured)")
    ax.errorbar(kn, l, yerr=lsd, fmt="s", color=LSH, capsize=3, label="MinHash + LSH (measured)")
    ax.plot(kn, [cb * x for x in n], "--", color=BRUTE, lw=1, label=f"fit: {cb * 1000:.2f} ms per 1,000 recipes")
    ax.plot(kn, [cl * x for x in n], "--", color=LSH, lw=1, label=f"fit: {cl * 1000:.4f} ms per 1,000 recipes")
    ax.set_xlabel("Recipes in the collection, n (thousands)")
    ax.set_ylabel("Time per query (ms)")
    ax.set_title("Query time grows linearly for both; LSH has a much smaller constant", loc="left", fontsize=11)
    ax.grid(axis="y", color=GRID)
    ax.legend(frameon=False, fontsize=9)
    fig.savefig(RESULTS / "query_time.png")
    plt.close(fig)

    # 1b. The report's one results graph: the two measured times and the gap between them.
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.fill_between(kn, l, b, color=BRUTE, alpha=0.08, lw=0)
    ax.plot(kn, b, "o-", color=BRUTE, lw=2, label="Brute force")
    ax.plot(kn, l, "s-", color=LSH, lw=2, label="MinHash + LSH")
    ax.annotate(f"Brute force: {b[-1]:.1f} ms", (kn[-1], b[-1]), textcoords="offset points",
                xytext=(-8, 8), ha="right", color=BRUTE, fontsize=10, fontweight="bold")
    ax.annotate(f"MinHash + LSH: {l[-1]:.2f} ms", (kn[-1], l[-1]), textcoords="offset points",
                xytext=(-8, 8), ha="right", color=LSH, fontsize=10, fontweight="bold")
    ax.annotate(f"{b[-1] / l[-1]:.0f}× faster", (kn[-1], (b[-1] + l[-1]) / 2), textcoords="offset points",
                xytext=(-12, 0), ha="right", va="center", color=INK, fontsize=10)
    ax.set_xlabel("Recipes in the collection, n (thousands)")
    ax.set_ylabel("Time per search (ms)")
    ax.set_ylim(0, max(b) * 1.15)
    ax.set_xlim(0, kn[-1] * 1.03)
    ax.set_title("Brute force slows down as recipes are added; LSH stays under 1 ms", loc="left", fontsize=11)
    ax.grid(axis="y", color=GRID)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper left")
    fig.savefig(RESULTS / "time_comparison.png")
    plt.close(fig)

    # 2. The same data on log-log axes, where the slope is the growth exponent.
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.loglog(n, b, "o-", color=BRUTE, label=f"Brute force (slope {slope(n, b):.2f})")
    ax.loglog(n, l, "s-", color=LSH, label=f"MinHash + LSH (slope {slope(n, l):.2f})")
    ax.set_xlabel("Recipes in the collection, n (log scale)")
    ax.set_ylabel("Time per query, ms (log scale)")
    ax.set_title("Log-log: a slope of 1 means linear growth", loc="left", fontsize=11)
    ax.grid(which="major", color=GRID)
    ax.legend(frameon=False)
    fig.savefig(RESULTS / "query_time_loglog.png")
    plt.close(fig)

    # 3. LSH build time (paid once) and candidates per query.
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.plot(kn, [r["lsh_build_s"] for r in rows], "s-", color=LSH, label="LSH build time (s)")
    ax.set_xlabel("Recipes in the collection, n (thousands)")
    ax.set_ylabel("Build time (s)")
    ax2 = ax.twinx()
    ax2.plot(kn, [r["candidates"] for r in rows], "^:", color="#8D6E63", label="Candidates per query")
    ax2.set_ylabel("Candidates re-scored per query")
    ax2.spines["right"].set_visible(True)
    lines = ax.get_lines() + ax2.get_lines()
    ax.legend(lines, [x.get_label() for x in lines], frameon=False, loc="upper left")
    ax.set_title("LSH pays a one-time build cost; candidates grow linearly with n", loc="left", fontsize=11)
    ax.grid(axis="y", color=GRID)
    fig.savefig(RESULTS / "build_time.png")
    plt.close(fig)

    # 4. The speedup itself: measured, next to the ceiling set by how many recipes each one scores.
    speed = [x / y for x, y in zip(b, l)]
    ratio = [r["n"] / r["candidates"] for r in rows]
    labels = [f"{x / 1000:,.0f}K" for x in n]
    fig, ax = plt.subplots(figsize=(7, 4.2))
    bars = ax.bar(labels, speed, color=LSH, width=0.6, label="Measured speedup (brute-force time / LSH time)")
    ax.bar_label(bars, labels=[f"{s:.0f}×" for s in speed], padding=3, fontsize=9, color=INK)
    ax.plot(labels, ratio, "--", color=BRUTE, lw=1.2,
            label=f"Recipes scored, brute force / LSH (about {statistics_mean(ratio):.0f}×)")
    ax.set_xlabel("Recipes in the collection, n")
    ax.set_ylabel("Speedup of LSH over brute force (×)")
    ax.set_ylim(0, max(ratio) * 1.15)
    ax.set_title("The speedup grows with n: 7× at 5,000 recipes, 82–91× from 150,000 up", loc="left", fontsize=11)
    ax.grid(axis="y", color=GRID)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=9, loc="center right")
    fig.savefig(RESULTS / "speedup.png")
    plt.close(fig)

    # Summary table for the report.
    lines = ["# Results summary", "",
             "Mean over the same 20 three-item fridges at every size (each query timed 5 times, median kept).", "",
             "| n | brute force (ms) | LSH (ms) | speedup | LSH build (s) | candidates | searches/s brute | searches/s LSH |",
             "|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in rows:
        lines.append(f"| {int(r['n']):,} | {r['brute_ms']:.1f} ± {r['brute_ms_sd']:.1f} | "
                     f"{r['lsh_ms']:.2f} ± {r['lsh_ms_sd']:.2f} | {r['speedup']:.0f}× | {r['lsh_build_s']:.2f} | "
                     f"{r['candidates']:,.0f} | {1000 / r['brute_ms']:,.0f} | {1000 / r['lsh_ms']:,.0f} |")
    lines += ["", f"Log-log slope of query time: brute force {slope(n, b):.2f}, LSH {slope(n, l):.2f} (1 = linear)."]
    (RESULTS / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print((RESULTS / "summary.md").read_text(encoding="utf-8").encode("ascii", "replace").decode())


if __name__ == "__main__":
    sys.exit(main())
