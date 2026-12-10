# CSCE 310 final project submission: What's in My Fridge?

Group: **[Group name]**. Joaquin [Last], Rohan [Last], Sarah [Last], Henry [Last].
Due **December 13**: one ZIP per group, uploaded to Canvas.

| Folder | Contents | Status |
|---|---|---|
| `code/` | The code submission: algorithms, tests, demo (page + `server.py`), and the one data file `recipes_rated_3_5.csv`; see `code/README.md` | Done |
| `experiments/` | Timing scripts (`run_timing.py`, `band_sweep.py`, `plot_results.py`, `per_fridge_check.py`); run from this folder, e.g. `python experiments/run_timing.py` | Done |
| `results/` | Timing results: CSVs, `summary.md`, the four figures, run logs | Done |
| `docs/` | `pseudocode.md`: the pseudocode and cost functions (also in the report) | Done |
| `report/` | LaTeX source (`report.tex`, `references.bib`, `figures/`) and the compiled `report.pdf` | Skeleton written; the team fills in the text, then compiles the PDF (Overleaf) |
| `slides/` | `whats_in_my_fridge.pptx`: 15 slides, about 10 minutes | Done; add names and group name |
| `video/` | The recorded presentation with the live demo | To record |

## Checklist before zipping

- [ ] Group name and every last name on slide 1, report page 1 and `code/README.md`
- [ ] Report: every guidance box replaced with real text, then guidance boxes turned off (`\guidesfalse`)
- [ ] `report/report.pdf` compiled (single column, 11pt), with title, group name and all names on page 1
- [ ] Video: everyone on camera, roughly equal time, live demo included, 15 minutes at most
- [ ] Video saved as `video/presentation.mp4` (or put a link in `video/link.txt` if the file is too large for Canvas)

## What goes in the ZIP

Only what the assignment asks for:

| Required | In the ZIP |
|---|---|
| Code with a README (setup, launch command, data) | `code/` (the data file is about 84 MB zipped) |
| Timing scripts | `experiments/` |
| Timing results and plots | `results/`: `timing.csv`, `band_sweep.csv`, `summary.md`, the four PNGs |
| Report: .tex and compiled PDF | `report/`: `report.tex`, `references.bib`, `figures/`, `report.pdf` |
| Slides | `slides/whats_in_my_fridge.pptx` |
| Video with live demo | `video/presentation.mp4` (or `video/link.txt`) |

Left out (they stay on disk): this README, `docs/` (the pseudocode is in the report), `report/README.md`,
`code/.vscode/`, `code/demo/.gitignore`, `results/*.log`, `slides/demo_screenshot.jpg`,
`slides/whats_in_my_fridge.pdf`, `video/README.txt`, `code/demo/node_modules/`, `__pycache__` and
`.pytest_cache`.

PowerShell, run from this folder, makes the ZIP:

```powershell
$here = (Get-Location).Path; $stage = Join-Path $env:TEMP "fridge_zip"; Remove-Item -Recurse -Force $stage -ErrorAction SilentlyContinue; robocopy . $stage /E /XD node_modules __pycache__ .pytest_cache .vscode "$here\docs" /XF *.tmp *.log .gitignore demo_screenshot.jpg whats_in_my_fridge.pdf "$here\README.md" "$here\report\README.md" "$here\video\README.txt" | Out-Null; Compress-Archive -Force "$stage\*" ..\whats_in_my_fridge_submission.zip
```
