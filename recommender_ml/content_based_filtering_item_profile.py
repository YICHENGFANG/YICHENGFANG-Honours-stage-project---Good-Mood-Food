from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize


@dataclass
class ContentBasedModel:
    item_index: Dict[int, int]
    index_item: List[int]
    item_matrix: np.ndarray
    vectorizer: TfidfVectorizer


def train_item_text_model(items: pd.DataFrame, max_features: int = 5000) -> ContentBasedModel:
    # Train a TF-IDF vectorizer on item tag_text and build an item feature matrix
    texts = items["tag_text"].fillna("").astype(str).tolist()
    item_ids = items["item_id"].astype(int).tolist()

    vectorizer = TfidfVectorizer(
        lowercase=True,
        token_pattern=r"(?u)\b\w+\b",
        max_features=max_features,
    )
    X = vectorizer.fit_transform(texts)

    # Normalize vectors to enable cosine similarity via dot product
    X = normalize(X, norm="l2")

    item_index = {item_id: idx for idx, item_id in enumerate(item_ids)}

    return ContentBasedModel(
        item_index=item_index,
        index_item=item_ids,
        item_matrix=X,
        vectorizer=vectorizer,
    )


def build_user_profiles(train: pd.DataFrame, model: ContentBasedModel) -> Dict[int, np.ndarray]:
    # Build user profile vectors by weighted averaging of interacted item vectors
    profiles: Dict[int, np.ndarray] = {}

    for uid, sub in train.groupby("user_id"):
        uid = int(uid)

        # Collect item vectors and weights for this user's interactions
        vecs = []
        weights = []
        for r in sub.itertuples(index=False):
            item_id = int(r.item_id)
            w = float(r.qty)

            if item_id not in model.item_index:
                continue

            idx = model.item_index[item_id]
            vecs.append(model.item_matrix[idx])
            weights.append(w)

        if not vecs:
            continue

        # Compute a weighted average in sparse space, then normalize to unit length
        weights_arr = np.array(weights, dtype=np.float32)
        weights_arr = weights_arr / (weights_arr.sum() + 1e-8)

        profile = vecs[0].multiply(weights_arr[0])
        for v, w in zip(vecs[1:], weights_arr[1:]):
            profile = profile + v.multiply(w)

        profile = normalize(profile, norm="l2")
        profiles[uid] = profile

    return profiles


def score_candidates_by_profile(
    user_profile,
    candidate_item_ids: List[int],
    model: ContentBasedModel,
) -> Dict[int, float]:
    # Score candidate items using cosine similarity between user profile and item vectors
    scores: Dict[int, float] = {}

    if user_profile is None:
        return {it: 0.0 for it in candidate_item_ids}

    for it in candidate_item_ids:
        idx = model.item_index.get(int(it))
        if idx is None:
            scores[int(it)] = 0.0
            continue

        ivec = model.item_matrix[idx]
        scores[int(it)] = float(user_profile.dot(ivec.T).toarray()[0][0])

    return scores


def rank_items(scores: Dict[int, float], k: int) -> List[int]:
    # Sort candidate items by score in descending order and return top-k item_ids
    if k <= 0:
        return []
    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    return [it for it, _ in ranked[:k]]
