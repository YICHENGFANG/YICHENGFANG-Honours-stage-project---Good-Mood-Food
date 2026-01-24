from typing import Dict, List
import pandas as pd


def build_popularity_rankings(train: pd.DataFrame, items: pd.DataFrame) -> Dict[int, List[int]]:
    # Merge training interactions with item metadata for restaurant-level ranking
    merged = train.merge(
        items[["item_id", "restaurant_id", "price", "discount", "status"]],
        on="item_id",
        how="inner",
    )

    # Keep only available items in baseline ranking
    merged = merged[merged["status"] == "available"].copy()

    if merged.empty:
        return {}

    # Aggregate total quantity per restaurant-item pair
    agg = (
        merged.groupby(["restaurant_id", "item_id"], as_index=False)
        .agg({"qty": "sum", "discount": "max", "price": "min"})
    )

    rankings: Dict[int, List[int]] = {}
    for rid, sub in agg.groupby("restaurant_id"):
        # Sort by popularity, then discount, then price for deterministic ordering
        sub = sub.sort_values(
            by=["qty", "discount", "price", "item_id"],
            ascending=[False, False, True, True],
            kind="mergesort",
        )
        rankings[int(rid)] = sub["item_id"].astype(int).tolist()

    return rankings


def recommend(rankings: Dict[int, List[int]], restaurant_id: int, k: int) -> List[int]:
    # Return the top-k items from a restaurant-specific popularity ranking
    if k <= 0:
        return []
    return rankings.get(int(restaurant_id), [])[:k]
