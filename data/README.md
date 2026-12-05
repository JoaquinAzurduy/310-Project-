# Data

We use `RAW_recipes.csv` from the Food.com dataset on Kaggle (about 230K
recipes). It is too big to commit, so each of us downloads it once.

## Download the full dataset

1. Sign in to Kaggle and open the dataset
   [Food.com Recipes and Interactions](https://www.kaggle.com/datasets/shuyangli94/food-com-recipes-and-user-interactions).
2. Download `RAW_recipes.csv` (or the whole zip and unzip it).
3. Put it here: `data/RAW_recipes.csv`.

Or use the Kaggle command-line tool (needs a Kaggle API token in `~/.kaggle/kaggle.json`):

```bash
kaggle datasets download -d shuyangli94/food-com-recipes-and-user-interactions -f RAW_recipes.csv -p data --unzip
```

We only use three columns: `id`, `name` and `ingredients` (a list stored as
text, for example `['eggs', 'milk', 'cheese']`).

## 1K sample (committed)

`data/sample/recipes_1k.csv` holds 1,000 random recipes with the same three
columns, so anyone can run the code and tests without the download. To
regenerate it from the full file (same seed, same recipes):

```bash
python data_loader.py --make-sample
```

## Loading recipes in code

```python
from data_loader import load_recipes

recipes = load_recipes()   # {recipe_id: (name, frozenset_of_ingredients)}
```

With no argument it loads `data/RAW_recipes.csv` if you have it, otherwise
the 1K sample. Ingredient names come back normalized (see `normalize.py`).
Run fridge input through `normalize.normalize_ingredients()` too, so both
sides use the same names.
