import pandas as pd

from baseline_popularity import build_popularity_rankings, recommend
from eval_metrics import hit_rate_at_k, recall_at_k, ndcg_at_k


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


def main():
    # Load prepared datasets from Phase 2 outputs
    items = pd.read_parquet("items.parquet")
    train = pd.read_parquet("train.parquet")
    test = pd.read_parquet("test.parquet")

    # Build popularity rankings using training interactions only
    rankings = build_popularity_rankings(train, items)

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

        for k in ks:
            rec = recommend(rankings, rid, k)
            results[k]["hit"].append(hit_rate_at_k(rec, gt_items, k))
            results[k]["recall"].append(recall_at_k(rec, gt_items, k))
            results[k]["ndcg"].append(ndcg_at_k(rec, gt_items, k))

    print("=== Baseline: Restaurant Popularity ===")
    for k in ks:
        hit = sum(results[k]["hit"]) / len(results[k]["hit"]) if results[k]["hit"] else 0.0
        rec = sum(results[k]["recall"]) / len(results[k]["recall"]) if results[k]["recall"] else 0.0
        nd = sum(results[k]["ndcg"]) / len(results[k]["ndcg"]) if results[k]["ndcg"] else 0.0
        print(f"K={k}  HitRate@K={hit:.4f}  Recall@K={rec:.4f}  NDCG@K={nd:.4f}")


if __name__ == "__main__":
    main()
