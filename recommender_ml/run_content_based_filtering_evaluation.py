import pandas as pd

from eval_metrics import hit_rate_at_k, recall_at_k, ndcg_at_k
from content_based_filtering_item_profile import (
    train_item_text_model,
    build_user_profiles,
    score_candidates_by_profile,
    rank_items,
)


def build_user_ground_truth(test: pd.DataFrame) -> dict:
    # Build a mapping from user_id to a list of ground-truth item_ids
    truth = {}
    for uid, sub in test.groupby("user_id"):
        truth[int(uid)] = sub["item_id"].astype(int).tolist()
    return truth


def infer_user_restaurant(items: pd.DataFrame, gt_items: list[int]) -> int | None:
    # Infer a user's target restaurant by taking the most frequent restaurant_id among ground-truth items
    gt_df = items[items["item_id"].isin(gt_items)]
    if gt_df.empty:
        return None
    return int(gt_df["restaurant_id"].mode().iloc[0])


def build_restaurant_candidates(items: pd.DataFrame, restaurant_id: int) -> list[int]:
    # Build a candidate set of available items within a given restaurant
    sub = items[(items["restaurant_id"] == restaurant_id) & (items["status"] == "available")]
    return sub["item_id"].astype(int).tolist()


def main():
    # Load prepared datasets
    items = pd.read_parquet("items.parquet")
    train = pd.read_parquet("train.parquet")
    test = pd.read_parquet("test.parquet")

    # Train a TF-IDF model on item tag_text fields
    item_text_model = train_item_text_model(items, max_features=5000)

    # Build per-user content profiles from training interactions
    user_profiles = build_user_profiles(train, item_text_model)

    # Build per-user ground truth from test interactions
    truth = build_user_ground_truth(test)

    ks = [5, 10]
    results = {k: {"hit": [], "recall": [], "ndcg": []} for k in ks}

    # Evaluate metrics per user and average across users
    for uid, gt_items in truth.items():
        if not gt_items:
            continue

        rid = infer_user_restaurant(items, gt_items)
        if rid is None:
            continue

        candidates = build_restaurant_candidates(items, rid)
        if not candidates:
            continue

        profile = user_profiles.get(int(uid))

        for k in ks:
            scores = score_candidates_by_profile(profile, candidates, item_text_model)
            rec = rank_items(scores, k)

            results[k]["hit"].append(hit_rate_at_k(rec, gt_items, k))
            results[k]["recall"].append(recall_at_k(rec, gt_items, k))
            results[k]["ndcg"].append(ndcg_at_k(rec, gt_items, k))

    print("=== Content-Based Filtering: TF-IDF Item Profiles ===")
    for k in ks:
        hit = sum(results[k]["hit"]) / len(results[k]["hit"]) if results[k]["hit"] else 0.0
        rec = sum(results[k]["recall"]) / len(results[k]["recall"]) if results[k]["recall"] else 0.0
        nd = sum(results[k]["ndcg"]) / len(results[k]["ndcg"]) if results[k]["ndcg"] else 0.0
        print(f"K={k}  HitRate@K={hit:.4f}  Recall@K={rec:.4f}  NDCG@K={nd:.4f}")


if __name__ == "__main__":
    main()
