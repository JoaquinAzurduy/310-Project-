"""Download the Food.com recipes dataset into data/ (run this once).

Usage:
    pip install kagglehub
    python download_data.py

kagglehub saves files in a hidden cache folder. This script then copies the
one file our code needs, RAW_recipes.csv, into the data/ folder.
data/ is listed in .gitignore, so the big CSV is never uploaded to GitHub.
"""
import os
import shutil

import kagglehub

DATASET = "shuyangli94/food-com-recipes-and-user-interactions"
WANTED = "RAW_recipes.csv"
DEST_DIR = "data"


def main():
    os.makedirs(DEST_DIR, exist_ok=True)
    target = os.path.join(DEST_DIR, WANTED)
    if os.path.exists(target):
        print(f"{target} already exists. Nothing to do.")
        return

    path = kagglehub.dataset_download(DATASET)
    print("Downloaded to:", path)

    # The file may sit inside a sub-folder, so search for it
    for root, _dirs, files in os.walk(path):
        if WANTED in files:
            shutil.copy(os.path.join(root, WANTED), target)
            print(f"Copied {WANTED} to {target}")
            return
    raise FileNotFoundError(f"{WANTED} was not found inside {path}")


if __name__ == "__main__":
    main()