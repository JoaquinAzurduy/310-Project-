# What's in My Fridge? — demo

A customer-facing recipe finder: type what's in your fridge, get the recipes that use the
most of it, and read the best match (ingredients, method, servings) right in the page, with
a print button. It searches the Food.com recipes rated 3.5 stars or higher: 238,855 of the
488,815 in the dataset after removing duplicates and rows that fail to parse.

Two tabs return exactly the same top 10, so the page doubles as the brute force vs index
comparison:

| Tab | Method | Code | Query time (all recipes) |
|---|---|---|---|
| Standard search | Brute force: score every recipe, O(n · m) | `brute_force.top_k_brute` (Track A) | ~100–150 ms |
| Fast search | Track A's inverted index, posting lists sorted by rank so it stops early | `ranked_index.RankedIndex` | ~0.5–1 ms |

Standard search is Joaquin's Track A brute force (`brute_force.py`, `scoring.py`) with the
`most_used` score. Fast search is `ranked_index.py`, which extends his `InvertedIndex`: the
plain index still scores every recipe that shares a fridge item (about 17% of them), while the
ranked index reads its sorted posting lists only until it has the top k. How it works and why it
returns the same answer: `docs/pseudocode/ranked_index.md`. `test_ranked_index.py` checks it
against `top_k_brute`, and `experiment_ranked_index.py` times all three on Joaquin's benchmark
setup.

The demo searches a bigger, richer copy of Food.com than the experiments (`recipes_ingredients.csv`,
which has quantities, servings and steps for the recipe view) and cleans it with its own loader in
`api/demo_data.py`, so its timings differ from `benchmarks/results/`.

## Star ratings

Only recipes rated **3.5 stars or higher** are searched; unrated recipes are left out too.
Ratings come from `recipes.csv` in Kaggle's
[Food.com - Recipes and Reviews](https://www.kaggle.com/datasets/irkaal/foodcom-recipes-and-reviews)
(columns `RecipeId`, `AggregatedRating`, `ReviewCount`), joined on recipe id.

The API downloads it from Kaggle by itself on the first start (`api/kaggle_ratings.py`): it
saves `data/recipes.csv.zip` (about 220 MB), reads the ratings once and caches them in
`data/ratings_cache.json`, so later starts don't download or reparse anything. The dataset is
public (CC0), so no Kaggle account is needed. If Kaggle ever asks for one, create an API token at
kaggle.com → Settings → API and save it as `~/.kaggle/access_token` (a `kaggle.json` key or the
`KAGGLE_API_TOKEN` / `KAGGLE_USERNAME` + `KAGGLE_KEY` variables work too).

You can also put `recipes.csv`, or the whole `archive.zip` from the dataset page, in `data/`
yourself. Set `KAGGLE_DOWNLOAD=0` to never download. If there are no ratings, the API searches
every recipe and the page says why. Set `MIN_RATING` (environment variable) to change the
cut-off, e.g. `MIN_RATING=4`.

## Run it

1. Put `recipes_ingredients.csv.zip` (or the unzipped `.csv`) in `data/`. The ratings download by themselves.
2. From the project root, install the Python packages and start the API:

   ```
   pip install -r requirements.txt fastapi uvicorn
   python -m uvicorn api.server:app --port 8000
   ```

   It loads every recipe, which takes about 30 seconds and 1 GB of memory. The first start
   also copies the full recipe text into `data/recipe_details.sqlite` (about 900 MB), which
   adds roughly 30 seconds once. Set `DEMO_N=50000` (environment variable) to load fewer recipes.

3. In a second terminal, start the page:

   ```
   cd demo
   npm install
   npm run dev
   ```

4. Open http://localhost:5173. The page waits until the API has finished loading.
   Customers choose how many results to see (top 10, 20, 50 or 100). A search is kept in the
   address bar (`?items=egg,milk,cheese&mode=standard&top=50`), so it can be bookmarked or shared.

## Present it live (public link)

```
powershell -ExecutionPolicy Bypass -File demo\start_public.ps1
```

This builds the page, starts the API (which also serves the page at http://localhost:8000), and
opens a free Cloudflare quick tunnel. The public `https://….trycloudflare.com` link is copied to
the clipboard. The first run downloads Cloudflare's `cloudflared.exe` into `demo\tools\`
(gitignored) and checks its signature. The link only works
while the laptop and that window stay open, and it **changes every run**, so update the slide
link right before presenting. Google Slides can't embed a live site: link a picture or button
on the slide to the URL (select it, Ctrl+K, paste). Clicking it in present mode opens a browser tab.

### Permanent link (no slide edits before presenting)

The slides link to **https://joaquinazurduy.github.io/310-Project-/**, which never changes. It is a
small page (`demo/link-page/index.html`) on this repo's `gh-pages` branch that forwards to whatever
tunnel is running, or says "The live demo is offline right now" when none is.

To make it work on your laptop, save the repo address once:

```
New-Item -ItemType Directory -Force demo\tools | Out-Null
"https://github.com/JoaquinAzurduy/310-Project-.git" | Set-Content demo\tools\pages-repo.txt
```

Then each `start_public.ps1` run commits the new tunnel address to `link.json` on `gh-pages` and
pushes it (you need push access to the repo), and marks it offline when you press Enter to close.
Only `index.html` and `link.json` live on `gh-pages`; `main` gets no commits from this. If the push
fails, the script carries on and the trycloudflare link still works. Pages must be turned on once by
the repo owner: Settings → Pages → Deploy from a branch → `gh-pages`, `/ (root)`.

## Notes

- `api/demo_data.py` loads and cleans the recipes, `ranked_index.py` is the fast index,
  and `api/server.py` serves the page.
- Results ignore pantry staples (salt, pepper, oil, butter, sugar, flour, ...), so a recipe can
  show "Just pantry staples to add".
- The dataset's cleaned ingredient lists drop some items (most often eggs), so a few recipes that
  use an ingredient don't match it. The recipe view ticks ingredients from the full original text.
