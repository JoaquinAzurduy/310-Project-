# Report (LaTeX)

| File | What it is |
|---|---|
| `report.tex` | The report, in the course's report template (`Report_template.tex`), with the five sections the assignment grades (Motivation, Problem Description, Formal Problem Definition, Solution Approaches, Implementation & Simulations) plus a Conclusion. Its focus is the speedup of MinHash + LSH over brute force and how it grows with n. References are inline (`thebibliography`), so there is no .bib file. Bold `[brackets]` mark what only the team can write |
| `figures/` | `time_comparison.png`, the report's one graph (a copy from `310-project/results/`, where the other plots are) |

## Compiling

LaTeX is not installed on this machine. Use **Overleaf**: upload `report.tex` and `figures/`, set the
compiler to pdfLaTeX, then download the PDF as `report/report.pdf`. No BibTeX step is needed.

Before submitting, search `report.tex` for `\textbf{[` and fill in every placeholder: group name, last names,
NUIDs, the personal story, the machine, and what the team learned.

## Where the numbers come from

| Numbers in the report | Source |
|---|---|
| Results graph and timing table (times, speedups, recipes scored), trade-off table, abstract, conclusion | `310-project/results/summary.md` (made from `timing.csv` by `experiments/plot_results.py`) |
| Food waste figures (30-40%, 133 billion pounds, $161.6 billion) | USDA, Food Loss and Waste FAQs (cited in the report) |
| Response-time limits (0.1 s, 1 s) | Nielsen, Usability Engineering (cited in the report) |
| Candidate probabilities for s = 0.4 and s = 0.1 | computed from 1 - (1 - s^3)^42 |
| Data counts (231,637 and 215,240 recipes, 7.0 ingredients each) | `code/README.md` (Data section) |
| Test count (10 tests) | `code/tests/` (`python -m pytest -q` from `code/`) |

Derived numbers: brute force per recipe 0.31 us (brute_ms / n at 150,000 and up), so about 320,000
recipes fill a 0.1 s budget; operation counts at n = 215,240: 645,720 lookups for brute force vs
378 + 745 + 2,493 = 3,616 for LSH (about 180x), and at n = 5,000: 15,000 vs about 952 (about 16x); candidates about
0.39% of n, so about 260 times fewer recipes scored; LSH tables 42 x 215,240 x 16 bytes, about
145 MB; build break-even 2.58 s / (66.7 - 0.81) ms, about 39 searches.
