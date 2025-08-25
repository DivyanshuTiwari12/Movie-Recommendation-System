import difflib
import pickle
import pandas as pd
import streamlit as st


# ---------------- Config ----------------
APP_TITLE = "🎬 Movie Recommender"
RECS_TO_SHOW = 5
TMDB_IMG_BASE = "https://image.tmdb.org/t/p/w342"
PLACEHOLDER = "https://via.placeholder.com/342x513?text=No+Poster"


# ---------------- Load artifacts ----------------
@st.cache_resource(show_spinner=False)
def load_artifacts():
    with open("artifacts/movie_list.pkl", "rb") as f:
        movies = pickle.load(f)
    with open("artifacts/similarity.pkl", "rb") as f:
        similarity = pickle.load(f)

    # Normalize to DataFrame if needed
    if not isinstance(movies, pd.DataFrame):
        movies = pd.DataFrame(movies)

    # Column resolution (case-insensitive)
    cols_l = {c.lower(): c for c in movies.columns}
    def has(col): return col in movies.columns or col in cols_l
    def col(col): return col if col in movies.columns else cols_l.get(col, col)

    if not has("title"):
        raise ValueError("movie_list.pkl must include a 'title' column")

    title_col = col("title")
    poster_url_col = col("poster_url") if has("poster_url") else None
    poster_path_col = col("poster_path") if has("poster_path") else None

    # Clean
    movies = movies.reset_index(drop=True).copy()
    movies["__title__"] = movies[title_col].astype(str)

    # Title -> first index mapping (dedupe friendly)
    title_to_idx = {}
    for i, t in enumerate(movies["__title__"]):
        title_to_idx.setdefault(t, i)

    meta = dict(
        title_col=title_col,
        poster_url_col=poster_url_col,
        poster_path_col=poster_path_col
    )
    return movies, similarity, title_to_idx, meta

movies, similarity, title_to_idx, META = load_artifacts()


# ---------------- Helpers ----------------
def _as_url_or_none(val) -> str | None:
    if pd.isna(val):
        return None
    s = str(val).strip()
    return s if s else None

def poster_for_row(row) -> str:
    """
    Prefer full poster_url; else build from poster_path; else placeholder.
    """
    puc = META["poster_url_col"]
    ppc = META["poster_path_col"]

    if puc and puc in row:
        u = _as_url_or_none(row[puc])
        if u and u.startswith(("http://", "https://")):
            return u

    if ppc and ppc in row:
        p = _as_url_or_none(row[ppc])
        if p:
            if p.startswith(("http://", "https://")):
                return p
            if not p.startswith("/"):
                p = "/" + p
            return TMDB_IMG_BASE + p

    return PLACEHOLDER

def resolve_title_to_index(query: str) -> int | None:
    # Exact
    if query in title_to_idx:
        return title_to_idx[query]
    # Case-insensitive exact
    lower_map = {t.lower(): t for t in title_to_idx.keys()}
    if query.lower() in lower_map:
        return title_to_idx[lower_map[query.lower()]]
    # Fuzzy closest
    match = difflib.get_close_matches(query, title_to_idx.keys(), n=1, cutoff=0.6)
    return title_to_idx[match[0]] if match else None

def recommend_by_index(idx: int, topn: int = RECS_TO_SHOW) -> pd.DataFrame:
    scores = list(enumerate(similarity[idx]))
    scores = sorted(scores, key=lambda x: x[1], reverse=True)
    inds = [i for i, _ in scores[1: topn + 1]]
    return movies.iloc[inds].copy()


# ---------------- UI ----------------
st.set_page_config(page_title="Movie Recommender", page_icon="🎬", layout="wide")
st.title(APP_TITLE)
st.caption("Type a movie name and get 5 similar recommendations (posters loaded from cached data).")

query = st.text_input("Search movie", placeholder="Start typing a movie title...")
run = st.button("Show Recommendation", type="primary")

st.divider()

if run:
    q = query.strip()
    if not q:
        st.warning("Please type a movie name.")
    else:
        idx = resolve_title_to_index(q)
        if idx is None:
            st.error("Movie not found. Try another title or check spelling.")
        else:
            # Selected movie
            selected = movies.iloc[idx]
            sel_title = selected[META["title_col"]]
            sel_poster = poster_for_row(selected)

            st.subheader("Selected movie")
            c0, _ = st.columns([1, 3])
            with c0:
                st.image(sel_poster, use_container_width=True)
                st.write(sel_title)

            # Recommendations
            st.subheader("You may also like")
            recs = recommend_by_index(idx, topn=RECS_TO_SHOW)
            if recs.empty:
                st.info("No recommendations available.")
            else:
                cols = st.columns(len(recs))
                for col, (_, r) in zip(cols, recs.iterrows()):
                    with col:
                        st.image(poster_for_row(r), use_container_width=True)
                        st.write(str(r[META["title_col"]]))
