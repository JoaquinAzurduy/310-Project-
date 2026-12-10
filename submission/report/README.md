# Report (LaTeX)

| File | What it is |
|---|---|
| `report.tex` | The report: every section has a gray "What goes here" guidance box, a drafted body, and red `[placeholders]` for what only the team can write |
| `references.bib` | BibTeX references (datasets, Broder, Indyk & Motwani, Leskovec et al., Levitin, Dietzfelbinger et al.) |
| `figures/` | Copies of the four plots from `../results/` |
| `../experiments/per_fridge_check.py` (not in this folder) | Prints the per-fridge numbers quoted in the Discussion (10th-best scores, candidates per fridge); run from `code/` |

If the course publishes an official report template, paste the content of `report.tex` into it and
use the template's preamble (a comment at the top of `report.tex` says the same).

## Compiling

LaTeX is not installed on this machine. Either:

- **Overleaf**: upload the whole `report/` folder (`report.tex`, `references.bib`, `figures/`), set the
  main document to `report.tex`, compiler pdfLaTeX. Overleaf runs BibTeX automatically.
- **MiKTeX (Windows)**: install MiKTeX, then from this folder run

  ```
  pdflatex report
  bibtex report
  pdflatex report
  pdflatex report
  ```

  MiKTeX installs missing packages (tcolorbox, algorithmicx, ...) on first use.

## Hiding the guidance boxes

In the preamble of `report.tex`, change

```
\guidestrue
```

to

```
\guidesfalse
```

Every "What goes here" box disappears. Red placeholders such as **[Last name]** stay visible on
purpose; search for `\placeholder{` to find them all before submitting.

## Where the numbers come from

All paths are relative to `submission/`. The results are final; if the experiments are ever re-run,
update the numbers listed here and copy the four PNGs from `results/` into `report/figures/` again.

| Numbers in the report | Source |
|---|---|
| Timing table (Table "timing"), abstract, Results, head-to-head table, Discussion, Conclusion: search times, speed-ups, build times, candidates, recall@10 per size, log-log slopes | `results/summary.md` (made from `results/timing.csv` by `code/experiments/plot_results.py`) |
| Band-sweep table (Table "bands") and the 66.7 ms brute-force time of that run | `results/band_sweep.csv` (copied with the CSV's own decimals, not summary.md's rounded copy) |
| S-curve values (Table "scurve") | computed from 1 - (1 - s^3)^42 |
| 10th-best exact scores per fridge, per-fridge candidate counts (42x3, 32x4, 25x4), the example fridges in Discussion | `experiments/per_fridge_check.py` (deterministic; does not depend on timing) |
| Dataset counts (231,637 / 231,522 / 215,240), 7.0 ingredients per recipe, 12,796 distinct names | `code/README.md` (Data section) |
| Test counts (11 tests) | `code/tests/` (`python -m pytest -q` from `code/`) |
| Figures | `results/*.png`, copied into `report/figures/` |

Derived numbers (recompute if the inputs change):

- candidates as a share of n: 0.38-0.39% at every size (candidates / n in `timing.csv`), hence "about 260 times fewer recipes scored" and the lookup ratio 645,720 / 2,493
- brute-force time per recipe: 0.25-0.41 us (brute_ms / n)
- LSH index size: 42 tables x 215,240 x (8-byte key + 8-byte id), about 145 MB
- break-even of the LSH build: 2.58 s / (66.7 - 0.81) ms, about 39 searches
- the 32x4 total of 7,114 candidates over 20 fridges (sum of the per-fridge list printed by `per_fridge_check.py`)
