# What's in My Fridge? — demo

A React page on top of a small Python API that runs the team's real code
(`combination_index.py`, `jaccard_brute.py`, `minhash_lsh.py`) on Food.com recipes.

| Tab | Owner | What it shows |
|---|---|---|
| Exact match | Joaquin | Brute force vs inverted index vs combination index: query times and the top 10 |
| Similar recipes | Rohan | Exact Jaccard vs MinHash + LSH for four band settings: speedup, candidates, recall@10 |
| Use up my fridge | Sarah | Greedy vs exact set cover for up to 8 fridge items |
| The data | Henry | What cleaning does: distinct ingredients, staples removed, top ingredients, build times |

## Run it

1. Put `recipes_ingredients.csv.zip` (or the unzipped `.csv`) in `data/`.
2. From the project root, install the Python packages and start the API:

   ```
   pip install -r requirements.txt fastapi uvicorn
   python -m uvicorn api.server:app --port 8000
   ```

   It loads the first 50,000 recipes and builds every index, which takes about 45 seconds.
   Set `DEMO_N=100000` (environment variable) to load more; the build takes longer and uses more memory.

3. In a second terminal, start the page:

   ```
   cd demo
   npm install
   npm run dev
   ```

4. Open http://localhost:5173. The page waits until the API has finished building.

## Notes

- The API code is in `api/`: `demo_data.py` loads and cleans the recipes, `server.py` serves the four tabs.
- The inverted index in `api/server.py` is a stand-in; swap in Joaquin's `inverted_index.py` once it is merged.
- The set cover code in `api/server.py` is a first version for the demo; replace it with Sarah's when it is ready.
- Exact Jaccard (`jaccard_brute.py`) doesn't break ties by recipe id, so recipes tied on score can appear in a
  different order than in the LSH list.
