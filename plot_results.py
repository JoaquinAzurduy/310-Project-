"""Plot runtime curves from benchmark CSVs (issue #24, D2).

Reads CSVs written by benchmark.py and draws two log-log charts side by side:
  left:  time per query vs number of recipes, one line per method
  right: one-time build cost (index, signatures...) vs number of recipes
On log-log axes a straight line means a power law, and its slope is the
exponent. The dashed gray line has slope 1 (linear growth), so a method that
runs parallel to it is Theta(N). The shaded band around each line goes from
the fastest to the slowest repeat.

Run:
  python plot_results.py            # the Track A figures from #28
  python plot_results.py a.csv b.csv --out fig.png --title "..."   # any CSVs

Several CSVs can go in one figure (e.g. brute force + index + LSH for #31);
each method keeps the same color in every figure.
"""
import argparse
import csv
import os

import matplotlib
matplotlib.use("Agg")  # draw to a file, no window needed
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter

from benchmark import RESULTS_DIR

# Color follows the method, in a fixed order (validated colorblind-safe).
METHODS = {
    "brute_force": ("Brute force", "#257de0"),
    "inverted_index": ("Inverted index", "#f47230"),
    "lsh": ("MinHash LSH", "#00b894"),
    "jaccard_brute": ("Jaccard brute force", "#f2a600"),
}
EXTRA_COLORS = ["#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXT, TEXT_2, GRID, AXIS, REFERENCE = "#191919", "#666666", "#ebebeb", "#cccccc", "#9a9a9a"

TRACK_A_FIGURES = [
    ("brute_vs_index.csv", "brute_vs_index.png", "Brute force vs inverted index: real Food.com data"),
    ("brute_vs_index_synthetic.csv", "brute_vs_index_synthetic.png",
     "Brute force vs inverted index: synthetic data up to 1M recipes"),
]


def read_rows(paths):
    """{method: [row, ...] sorted by size} from one or more benchmark CSVs."""
    by_method = {}
    for path in paths:
        with open(path) as f:
            for row in csv.DictReader(f):
                row = {k: (v if k == "method" else float(v)) for k, v in row.items()}
                by_method.setdefault(row["method"], []).append(row)
    for rows in by_method.values():
        rows.sort(key=lambda r: r["n_recipes"])
    return by_method


def style(method, order):
    """(short name, color) for a method; color follows the method, never its position."""
    if method in METHODS:
        return METHODS[method]
    extra = [m for m in order if m not in METHODS]
    return method.replace("_", " ").capitalize(), EXTRA_COLORS[extra.index(method) % len(EXTRA_COLORS)]


def size_label(n, _pos=None):
    if n >= 1e6:
        return f"{n / 1e6:g}M"
    return f"{n / 1e3:g}K" if n >= 1e3 else f"{n:g}"


def ms_label(ms, _pos=None):
    if ms >= 1000:
        return f"{ms / 1000:g} s"
    return f"{ms:g} ms"


def short_ms(ms):
    if ms >= 1000:
        return f"{ms / 1000:.1f} s"
    return f"{ms:.0f} ms" if ms >= 10 else f"{ms:.1f} ms" if ms >= 1 else f"{ms:.2f} ms"


def setup_axes(ax, title):
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_title(title, loc="left", fontsize=11, color=TEXT, pad=10)
    ax.set_xlabel("Recipes in the database (log scale)", color=TEXT_2, fontsize=9)
    ax.xaxis.set_major_formatter(FuncFormatter(size_label))
    ax.yaxis.set_major_locator(LogLocator(base=10))
    ax.yaxis.set_major_formatter(FuncFormatter(ms_label))
    for axis in (ax.xaxis, ax.yaxis):
        axis.set_minor_formatter(NullFormatter())
    ax.tick_params(colors=TEXT_2, labelsize=8.5, which="both", length=0)
    ax.grid(True, which="major", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)


def slope_one(ax, xs, y_start):
    """Dashed reference line of slope 1 from (xs[0], y_start); returns its end label."""
    x0, x1 = xs[0], xs[-1]
    y1 = y_start * x1 / x0
    ax.plot([x0, x1], [y_start, y1], linestyle=(0, (4, 3)), color=REFERENCE, linewidth=1.2, zorder=1)
    return (x1, y1, "linear growth (slope 1)", TEXT_2, 8)


def draw_series(ax, rows, label, color, y_key, band=None):
    xs = [r["n_recipes"] for r in rows]
    ys = [r[y_key] for r in rows]
    if band:
        ax.fill_between(xs, [r[band[0]] for r in rows], [r[band[1]] for r in rows],
                        color=color, alpha=0.18, linewidth=0, zorder=2)
    ax.plot(xs, ys, color=color, linewidth=2, marker="o", markersize=5.5,
            markeredgecolor="white", markeredgewidth=1.2, label=label, zorder=3)
    return xs, ys


def end_labels(ax, ends, min_gap=11):
    """Labels at the right end of lines, nudged apart (at least min_gap points)
    so labels of close lines never overlap. ends: (x, y, text, color, size)."""
    ax.autoscale_view()
    to_points = 72 / ax.figure.dpi
    placed = sorted((ax.transData.transform((x, y))[1] * to_points, x, y, text, color, size)
                    for x, y, text, color, size in ends)
    previous = None
    for y_pt, x, y, text, color, size in placed:
        target = y_pt if previous is None else max(y_pt, previous + min_gap)
        previous = target
        ax.annotate(text, (x, y), xytext=(8, target - y_pt), textcoords="offset points",
                    color=color, fontsize=size, va="center")


def decade_ticks(ax, xs):
    """Ticks at 1K, 10K, 100K, 1M, only inside the measured range."""
    ax.set_xticks([t for t in (1e2, 1e3, 1e4, 1e5, 1e6, 1e7) if min(xs) * 0.99 <= t <= max(xs) * 1.01])


def panel(ax, by_method, methods, y_key, band, labels):
    """Draw one chart; returns {method: (legend label, line handle)}."""
    ends, all_x, first_y = [], [], []
    for method in methods:
        name, color = style(method, list(by_method))
        xs, ys = draw_series(ax, by_method[method], labels.get(method, name), color, y_key, band)
        ends.append((xs[-1], ys[-1], f"{name}  {short_ms(ys[-1])}", TEXT, 8.5))
        all_x += xs
        first_y.append(ys[0])
    ends.append(slope_one(ax, sorted(set(all_x)), min(first_y) / 3))
    end_labels(ax, ends)
    decade_ticks(ax, all_x)


def plot(paths, out, title, labels=None, note=None):
    """Draw the figure.

    labels: {method: legend label}, e.g. to add LSH's recall; end-of-line
            labels keep the short name.
    note:   an extra line under the subtitle.
    """
    labels = labels or {}
    by_method = read_rows(paths)
    order = list(by_method)
    fig, (left, right) = plt.subplots(1, 2, figsize=(11, 5.0), dpi=200,
                                      gridspec_kw={"width_ratios": [1.35, 1], "wspace": 0.5})
    fig.patch.set_facecolor("white")
    # Fixed before the end labels are placed (they are spaced in points).
    # Top to bottom: title, subtitle, optional note, legend row, charts.
    legend_top = 0.835 if note else 0.875
    fig.subplots_adjust(left=0.07, right=0.88, top=legend_top - 0.115, bottom=0.12)

    first = next(iter(by_method.values()))[0]
    setup_axes(left, "Time per search")
    panel(left, by_method, order, "query_ms", ("query_ms_min", "query_ms_max"), labels)

    setup_axes(right, "One-time build cost")
    builders = [m for m in order if min(r["build_ms"] for r in by_method[m]) > 0.05]
    if builders:
        panel(right, by_method, builders, "build_ms", None, labels)
    else:
        right.text(0.5, 0.5, "No method builds anything", transform=right.transAxes,
                   ha="center", color=TEXT_2)

    for ax in (left, right):  # room on the right for the end-of-line labels
        lo, hi = ax.get_xlim()
        ax.set_xlim(lo, hi * 4.5)

    # One legend for both charts, in a row above them (a method has one color everywhere).
    handles, names = left.get_legend_handles_labels()
    if len(handles) > 1:
        fig.legend(handles, names, loc="upper left", bbox_to_anchor=(0.065, legend_top),
                   ncol=len(handles), frameon=False, fontsize=8.5, labelcolor=TEXT,
                   handlelength=2.2, columnspacing=1.6)

    fig.text(0.07, 0.955, title, ha="left", fontsize=13, color=TEXT, fontweight="bold")
    fig.text(0.07, 0.91, f"Median of {int(first['repeats'])} repeats, {int(first['n_queries'])} "
             "fridges per repeat. Shaded band: fastest to slowest repeat. Both axes are logarithmic.",
             color=TEXT_2, fontsize=9)
    if note:
        fig.text(0.07, 0.872, note, color=TEXT_2, fontsize=9)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    fig.savefig(out, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out


def main():
    parser = argparse.ArgumentParser(description="Plot runtime curves from benchmark CSVs")
    parser.add_argument("csv", nargs="*", help="benchmark CSVs (default: the Track A results)")
    parser.add_argument("--out", help="PNG to write (default: next to the first CSV)")
    parser.add_argument("--title", default="Runtime vs database size")
    args = parser.parse_args()

    if args.csv:
        out = args.out or os.path.splitext(args.csv[0])[0] + ".png"
        print("Wrote", plot(args.csv, out, args.title))
        return
    for csv_name, png_name, title in TRACK_A_FIGURES:
        path = os.path.join(RESULTS_DIR, csv_name)
        print("Wrote", os.path.relpath(plot([path], os.path.join(RESULTS_DIR, png_name), title)))


if __name__ == "__main__":
    main()
