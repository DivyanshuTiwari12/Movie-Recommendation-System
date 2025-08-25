import os
import time
import pickle
import requests
import pandas as pd

API_KEY = os.getenv("TMDB_API_KEY")
if not API_KEY:
    raise RuntimeError("TMDB_API_KEY not set. Set it and rerun.")

SEARCH_URL = "https://api.themoviedb.org/3/search/movie"
IMG_BASE = "https://image.tmdb.org/t/p/w342"

def fetch_poster_path(title: str, year: int | None):
    try:
        params = {"api_key": API_KEY, "query": title}
        if year:
            params["year"] = year
        r = requests.get(SEARCH_URL, params=params, timeout=8)
        if r.status_code != 200:
            return None
        results = r.json().get("results", [])
        if not results:
            return None
        return results[0].get("poster_path")
    except Exception:
        return None

# 1) Load pickled movies
with open("artifacts/movie_list.pkl", "rb") as f:
    movies = pickle.load(f)
if not isinstance(movies, pd.DataFrame):
    movies = pd.DataFrame(movies)

if "title" not in movies.columns:
    raise ValueError("movie_list.pkl must include a 'title' column.")

# 2) Optional year extraction to improve matching
year_col = None
for c in ["year", "release_year", "release_date", "releaseDate"]:
    if c in movies.columns:
        year_col = c
        break

# 3) Add/refresh poster_path only where missing
if "poster_path" not in movies.columns:
    movies["poster_path"] = None

to_fill = movies[movies["poster_path"].isna()].copy()

for i, row in to_fill.iterrows():
    title = str(row["title"])
    year = None
    if year_col and pd.notna(row[year_col]):
        s = str(row[year_col])
        year = int(s[:4]) if s[:4].isdigit() else None

    p = fetch_poster_path(title, year)
    movies.at[i, "poster_path"] = p

    if i % 20 == 0:
        print(f"{i}/{len(movies)}: {title} -> {p}")
        time.sleep(0.3)  # gentle rate

# 4) Create full poster_url for the app (no runtime API)
def to_url(p):
    if pd.isna(p) or not str(p).strip():
        return None
    s = str(p).strip()
    if s.startswith(("http://", "https://")):
        return s
    if not s.startswith("/"):
        s = "/" + s
    return IMG_BASE + s

movies["poster_url"] = movies["poster_path"].apply(to_url)

# 5) Save back to the same pickle
with open("artifacts/movie_list.pkl", "wb") as f:
    pickle.dump(movies, f)

print("Enrichment complete: poster_path/poster_url saved into artifacts/movie_list.pkl")
