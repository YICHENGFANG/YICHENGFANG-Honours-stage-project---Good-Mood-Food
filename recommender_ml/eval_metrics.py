import math
from typing import List


def hit_rate_at_k(recommended: List[int], ground_truth: List[int], k: int) -> float:
    # Return 1.0 if any relevant item appears in the top-k recommendation list
    if k <= 0:
        return 0.0
    topk = set(recommended[:k])
    gt = set(ground_truth)
    return 1.0 if (topk & gt) else 0.0


def recall_at_k(recommended: List[int], ground_truth: List[int], k: int) -> float:
    # Compute recall@k using binary relevance
    if k <= 0 or not ground_truth:
        return 0.0
    topk = set(recommended[:k])
    gt = set(ground_truth)
    return len(topk & gt) / len(gt)


def dcg_at_k(recommended: List[int], ground_truth: List[int], k: int) -> float:
    # Compute DCG@k with binary relevance and logarithmic discount
    if k <= 0 or not ground_truth:
        return 0.0

    gt = set(ground_truth)
    score = 0.0
    for rank, item_id in enumerate(recommended[:k], start=1):
        if item_id in gt:
            score += 1.0 / math.log2(rank + 1.0)
    return score


def ndcg_at_k(recommended: List[int], ground_truth: List[int], k: int) -> float:
    # Compute NDCG@k by normalizing DCG@k with ideal DCG@k
    if k <= 0 or not ground_truth:
        return 0.0

    actual = dcg_at_k(recommended, ground_truth, k)

    ideal_hits = min(len(ground_truth), k)
    ideal = 0.0
    for rank in range(1, ideal_hits + 1):
        ideal += 1.0 / math.log2(rank + 1.0)

    return actual / ideal if ideal > 0 else 0.0
