"""Downloads the star ratings file from Kaggle when data/ doesn't have it yet.

Dataset: "Food.com - Recipes and Reviews" (irkaal/foodcom-recipes-and-reviews), CC0.
Only recipes.csv is needed; Kaggle serves it zipped as recipes.csv.zip (about 220 MB),
which api/demo_data.py reads directly.

The dataset is public, so no Kaggle account is needed today. If Kaggle starts asking for
one, the download sends your Kaggle credentials when they are set up the usual way:
    KAGGLE_API_TOKEN, or ~/.kaggle/access_token        (API tokens)
    KAGGLE_USERNAME + KAGGLE_KEY, or ~/.kaggle/kaggle.json   (legacy API keys)
Set KAGGLE_DOWNLOAD=0 to turn the download off.
"""
import base64
import json
import os
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

DATASET = "irkaal/foodcom-recipes-and-reviews"
FILE = "recipes.csv"
URL = f"https://www.kaggle.com/api/v1/datasets/download/{DATASET}/{FILE}"
DATASET_PAGE = f"https://www.kaggle.com/datasets/{DATASET}"


def enabled():
    return os.environ.get("KAGGLE_DOWNLOAD", "1") != "0"


def _read(path):
    try:
        return path.read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def _auth_header():
    """Authorization header from the standard Kaggle credential locations, or None."""
    token = os.environ.get("KAGGLE_API_TOKEN")
    if token and Path(token).exists():
        token = _read(Path(token))
    for name in ("access_token", "access_token.txt"):
        if not token:
            token = _read(Path.home() / ".kaggle" / name)
    if token:
        return f"Bearer {token}"
    user, key = os.environ.get("KAGGLE_USERNAME"), os.environ.get("KAGGLE_KEY")
    if not (user and key):
        try:
            creds = json.loads(_read(Path.home() / ".kaggle" / "kaggle.json") or "{}")
            user, key = creds.get("username"), creds.get("key")
        except ValueError:
            pass
    if user and key:
        return "Basic " + base64.b64encode(f"{user}:{key}".encode()).decode()
    return None


class _DropAuthOnRedirect(urllib.request.HTTPRedirectHandler):
    """Kaggle redirects to a signed Google Cloud Storage URL: never forward credentials there."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and urllib.parse.urlsplit(newurl).hostname != urllib.parse.urlsplit(req.full_url).hostname:
            new.remove_header("Authorization")
        return new


def download(dest_dir, progress=lambda msg: None, timeout=60):
    """Downloads recipes.csv.zip into dest_dir and returns its path.

    Raises RuntimeError with a sentence the page can show if anything goes wrong.
    Writes to a .part file first, so a broken download never looks like a finished one.
    """
    dest = Path(dest_dir) / "recipes.csv.zip"
    part = dest.with_name(dest.name + ".part")
    req = urllib.request.Request(URL, headers={"User-Agent": "whats-in-my-fridge-demo"})
    auth = _auth_header()
    if auth:
        req.add_header("Authorization", auth)
    opener = urllib.request.build_opener(_DropAuthOnRedirect)
    progress("Downloading star ratings from Kaggle")
    try:
        with opener.open(req, timeout=timeout) as resp, open(part, "wb") as out:
            total_mb = int(resp.headers.get("Content-Length") or 0) >> 20
            done, shown = 0, -1
            while chunk := resp.read(1 << 20):
                out.write(chunk)
                done += len(chunk)
                mb = done >> 20
                if mb // 5 != shown:
                    shown = mb // 5
                    of = f" of {total_mb}" if total_mb else ""
                    progress(f"Downloading star ratings from Kaggle ({mb}{of} MB, first run only)")
    except urllib.error.HTTPError as e:
        part.unlink(missing_ok=True)
        if e.code in (401, 403):
            raise RuntimeError(
                "Kaggle asked for a sign-in to download the star ratings. Create an API token at "
                "kaggle.com → Settings → API and save it as ~/.kaggle/access_token, then restart the API.") from e
        raise RuntimeError(f"Kaggle didn't send the star ratings (HTTP {e.code}).") from e
    except (urllib.error.URLError, OSError) as e:
        part.unlink(missing_ok=True)
        raise RuntimeError(f"Couldn't download the star ratings from Kaggle ({e}). Check the internet connection and restart the API.") from e
    if not zipfile.is_zipfile(part):
        part.unlink(missing_ok=True)
        raise RuntimeError("Kaggle sent something other than the ratings zip file.")
    os.replace(part, dest)
    return dest
