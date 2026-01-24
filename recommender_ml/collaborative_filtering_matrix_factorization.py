from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize


@dataclass
class SVDModel:
    user_index: Dict[int, int]
    item_index: Dict[int, int]
    index_user: List[int]
    index_item: List[int]
    user_factors: np.ndarray
    item_factors: np.ndarray


def build_interaction_matrix(train: pd.DataFrame) -> Tuple[np.ndarray, List[int], List[int], Dict[int, int], Dict[int, int]]:
    # Build a dense user-item interaction matrix from implicit feedback data
    users = sorted(train["user_id"].unique().tolist())
    items = sorted(train["item_id"].unique().tolist())

    user_index = {u: i for i, u in enumerate(users)}
    item_index = {it: j for j, it in enumerate(items)}

    mat = np.zeros((len(users), len(items)), dtype=np.float32)
    for r in train.itertuples(index=False):
        ui = user_index[int(r.user_id)]
        ij = item_index[int(r.item_id)]
        mat[ui, ij] += float(r.qty)

    return mat, users, items, user_index, item_index


def train_svd_cf(train: pd.DataFrame, n_components: int = 32, random_state: int = 42) -> SVDModel:
    # Train a truncated SVD model on the user-item interaction matrix
    mat, users, items, user_index, item_index = build_interaction_matrix(train)

    if mat.shape[0] < 2 or mat.shape[1] < 2:
        user_factors = np.zeros((mat.shape[0], 2), dtype=np.float32)
        item_factors = np.zeros((mat.shape[1], 2), dtype=np.float32)
        return SVDModel(user_index, item_index, users, items, user_factors, item_factors)

    k = min(n_components, mat.shape[0] - 1, mat.shape[1] - 1)
    k = max(2, k)

    svd = TruncatedSVD(n_components=k, random_state=random_state)
    user_factors = svd.fit_transform(mat)
    item_factors = svd.components_.T

    user_factors = normalize(user_factors)
    item_factors = normalize(item_factors)

    return SVDModel(
        user_index=user_index,
        item_index=item_index,
        index_user=users,
        index_item=items,
        user_factors=user_factors,
        item_factors=item_factors,
    )


def score_items_for_user(model: SVDModel, user_id: int, candidate_item_ids: List[int]) -> Dict[int, float]:
    # Compute CF scores for a user over a candidate set using dot-product similarity
    if user_id not in model.user_index:
        return {it: 0.0 for it in candidate_item_ids}

    uvec = model.user_factors[model.user_index[user_id]]
    scores: Dict[int, float] = {}

    for it in candidate_item_ids:
        if it in model.item_index:
            ivec = model.item_factors[model.item_index[it]]
            scores[it] = float(np.dot(uvec, ivec))
        else:
            scores[it] = 0.0

    return scores


def rank_items(scores: Dict[int, float], k: int) -> List[int]:
    # Sort candidate items by score in descending order and return top-k item_ids
    if k <= 0:
        return []
    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    return [it for it, _ in ranked[:k]]
