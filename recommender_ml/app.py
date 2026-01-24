import os
from typing import List, Optional, Dict, Any

import numpy as np
import pandas as pd
from fastapi import FastAPI
from pydantic import BaseModel

import mysql.connector
from mysql.connector import Error

from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass


app = FastAPI(title="Good Mood Food Recommender (Python)")

# -----------------------------
# Request / Response Schemas
# -----------------------------
class RecommendRequest(BaseModel):
    user_id: int
    restaurant_id: int
    limit: int = 5
    mood: Optional[str] = None
    algorithm: str = "hybrid"  # keep consistent with Node


class RecommendResponse(BaseModel):
    user_id: int
    restaurant_id: int
    algorithm_used: str
    recommended_item_ids: List[int]


# -----------------------------
# DB Utilities
# -----------------------------
def get_db_conn():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "food_recommendation"),
    )


def read_sql(query: str, params: Optional[tuple] = None) -> pd.DataFrame:
    conn = None
    try:
        conn = get_db_conn()
        df = pd.read_sql(query, conn, params=params)
        return df
    finally:
        if conn is not None and conn.is_connected():
            conn.close()


# -----------------------------
# Data Fetching
# -----------------------------
def fetch_interactions() -> pd.DataFrame:
    # Use delivered orders only to represent confirmed preference
    q = """
    SELECT
      o.user_id,
      oi.item_id,
      SUM(oi.quantity) AS qty,
      MAX(o.order_time) AS last_time
    FROM orders o
    JOIN order_item oi ON o.order_id = oi.order_id
    WHERE o.status = 'delivered'
    GROUP BY o.user_id, oi.item_id
    """
    return read_sql(q)


def fetch_candidates(restaurant_id: int) -> pd.DataFrame:
    q = """
    SELECT
      item_id,
      restaurant_id,
      name,
      description,
      price,
      status,
      discount
    FROM menu_item
    WHERE restaurant_id = %s
      AND status = 'available'
    """
    return read_sql(q, (restaurant_id,))


def fetch_restaurant_popularity(restaurant_id: int) -> pd.DataFrame:
    # Popularity within a restaurant based on delivered orders
    q = """
    SELECT
      oi.item_id,
      SUM(oi.quantity) AS total_qty
    FROM orders o
    JOIN order_item oi ON o.order_id = oi.order_id
    WHERE o.status = 'delivered'
      AND o.restaurant_id = %s
    GROUP BY oi.item_id
    """
    return read_sql(q, (restaurant_id,))


# -----------------------------
# ML Model (SVD Collaborative Filtering)
# -----------------------------
class SVDRecommender:
    def __init__(self, n_components: int = 8, random_state: int = 42):
        self.n_components = n_components
        self.random_state = random_state
        self.user_index: Dict[int, int] = {}
        self.item_index: Dict[int, int] = {}
        self.index_user: List[int] = []
        self.index_item: List[int] = []
        self.user_factors: Optional[np.ndarray] = None
        self.item_factors: Optional[np.ndarray] = None
        self.fitted: bool = False

    def fit(self, interactions: pd.DataFrame) -> None:
        if interactions.empty:
            self.fitted = False
            return

        users = sorted(interactions["user_id"].unique().tolist())
        items = sorted(interactions["item_id"].unique().tolist())

        self.user_index = {u: i for i, u in enumerate(users)}
        self.item_index = {it: j for j, it in enumerate(items)}
        self.index_user = users
        self.index_item = items

        # Build user-item matrix with qty as implicit feedback strength
        m = np.zeros((len(users), len(items)), dtype=np.float32)
        for row in interactions.itertuples(index=False):
            ui = self.user_index.get(int(row.user_id))
            ij = self.item_index.get(int(row.item_id))
            if ui is not None and ij is not None:
                m[ui, ij] = float(row.qty)

        # If matrix too small, skip fitting
        if m.shape[0] < 2 or m.shape[1] < 2:
            self.fitted = False
            return

        k = min(self.n_components, m.shape[0] - 1, m.shape[1] - 1)
        if k < 2:
            self.fitted = False
            return

        svd = TruncatedSVD(n_components=k, random_state=self.random_state)
        user_latent = svd.fit_transform(m)  # (n_users, k)
        item_latent = svd.components_.T      # (n_items, k)

        # Normalize for cosine-like scoring
        self.user_factors = normalize(user_latent)
        self.item_factors = normalize(item_latent)
        self.fitted = True

    def score_items_for_user(self, user_id: int, item_ids: List[int]) -> Dict[int, float]:
        if not self.fitted or self.user_factors is None or self.item_factors is None:
            return {it: 0.0 for it in item_ids}

        if user_id not in self.user_index:
            # Cold-start user: return zero scores and let baseline handle
            return {it: 0.0 for it in item_ids}

        uvec = self.user_factors[self.user_index[user_id]]
        scores: Dict[int, float] = {}

        for it in item_ids:
            if it in self.item_index:
                ivec = self.item_factors[self.item_index[it]]
                scores[it] = float(np.dot(uvec, ivec))
            else:
                scores[it] = 0.0

        return scores


MODEL = SVDRecommender(n_components=8, random_state=42)
MODEL_READY = False


def ensure_model():
    global MODEL_READY
    if MODEL_READY:
        return
    interactions = fetch_interactions()
    MODEL.fit(interactions)
    MODEL_READY = True


# -----------------------------
# Baseline Fallback (Popularity + Discount)
# -----------------------------
def baseline_rank(user_id: int, restaurant_id: int, limit: int) -> List[int]:
    candidates = fetch_candidates(restaurant_id)
    if candidates.empty:
        return []

    pop = fetch_restaurant_popularity(restaurant_id)
    pop_map = {int(r.item_id): float(r.total_qty) for r in pop.itertuples(index=False)} if not pop.empty else {}

    # Rank by popularity first, then by discount, then by price ascending
    candidates["pop"] = candidates["item_id"].apply(lambda x: pop_map.get(int(x), 0.0))
    candidates["disc"] = candidates["discount"].astype(float)
    candidates["price_f"] = candidates["price"].astype(float)

    ranked = candidates.sort_values(
        by=["pop", "disc", "price_f"],
        ascending=[False, False, True],
        kind="mergesort",
    )

    return ranked["item_id"].astype(int).head(limit).tolist()


# -----------------------------
# Hybrid Recommend (ML + Baseline)
# -----------------------------
def hybrid_recommend(user_id: int, restaurant_id: int, limit: int, mood: Optional[str]) -> List[int]:
    ensure_model()

    candidates = fetch_candidates(restaurant_id)
    if candidates.empty:
        return []

    cand_ids = candidates["item_id"].astype(int).tolist()

    # ML scores from SVD collaborative filtering
    ml_scores = MODEL.score_items_for_user(user_id, cand_ids)

    # Baseline scores for tie-break and cold-start
    pop = fetch_restaurant_popularity(restaurant_id)
    pop_map = {int(r.item_id): float(r.total_qty) for r in pop.itertuples(index=False)} if not pop.empty else {}

    disc_map = {int(r.item_id): float(r.discount) for r in candidates.itertuples(index=False)}
    price_map = {int(r.item_id): float(r.price) for r in candidates.itertuples(index=False)}

    # Mood-driven weighting (simple, explainable)
    # - tired/stressed: more exploitation (higher ML weight)
    # - excited/adventurous: more exploration (higher popularity/discount weight)
    mood_norm = (mood or "").strip().lower()
    if mood_norm in ["tired", "stressed", "sad"]:
        w_ml = 0.75
    elif mood_norm in ["excited", "adventurous", "happy"]:
        w_ml = 0.45
    else:
        w_ml = 0.60

    w_base = 1.0 - w_ml

    def base_score(item_id: int) -> float:
        # Normalize baseline components to keep scale stable
        p = pop_map.get(item_id, 0.0)
        d = disc_map.get(item_id, 0.0)
        # Price acts as a mild penalty
        pr = price_map.get(item_id, 0.0)
        return (0.8 * p) + (0.2 * d) - (0.01 * pr)

    scored = []
    for it in cand_ids:
        s_ml = ml_scores.get(it, 0.0)
        s_b = base_score(it)
        score = (w_ml * s_ml) + (w_base * s_b)
        scored.append((it, score))

    scored.sort(key=lambda x: x[1], reverse=True)
    return [it for it, _ in scored[:limit]]


# -----------------------------
# API Endpoints
# -----------------------------
@app.get("/health")
def health():
    return {"ok": True}


@app.post("/recommend", response_model=RecommendResponse)
def recommend(req: RecommendRequest):
    algo = (req.algorithm or "hybrid").strip().lower()
    limit = max(1, min(int(req.limit), 50))

    if algo == "baseline":
        ids = baseline_rank(req.user_id, req.restaurant_id, limit)
        return RecommendResponse(
            user_id=req.user_id,
            restaurant_id=req.restaurant_id,
            algorithm_used="baseline",
            recommended_item_ids=ids,
        )

    # Default to hybrid
    ids = hybrid_recommend(req.user_id, req.restaurant_id, limit, req.mood)
    return RecommendResponse(
        user_id=req.user_id,
        restaurant_id=req.restaurant_id,
        algorithm_used="hybrid",
        recommended_item_ids=ids,
    )
