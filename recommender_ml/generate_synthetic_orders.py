import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, List, Tuple

import mysql.connector

from config import DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME

random.seed(42)

MOODS = ["Happy", "Cozy", "Energetic", "Stressed", "Tired", "Bored"]

MOOD_TO_TAGS: Dict[str, List[str]] = {
    "Happy": ["sweet", "italian", "japanese", "comfort"],
    "Cozy": ["italian", "comfort", "chinese", "sweet"],
    "Energetic": ["healthy", "japanese", "spicy", "indian"],
    "Stressed": ["comfort", "spicy", "sweet", "indian"],
    "Tired": ["comfort", "chinese", "italian", "sweet"],
    "Bored": ["spicy", "japanese", "sweet", "chinese"],
}


@dataclass
class ItemRow:
    item_id: int
    restaurant_id: int
    price: float
    discount: float
    tag_text: str


def connect_db():
    # Create a MySQL connection
    return mysql.connector.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        autocommit=False,
    )


def fetch_customer_user_ids(cur) -> List[int]:
    # Load customer user ids only
    cur.execute("""
        SELECT user_id
        FROM `user`
        WHERE user_type = 'customer'
        ORDER BY user_id
    """)
    return [int(r[0]) for r in cur.fetchall()]


def fetch_items(cur) -> List[ItemRow]:
    # Load available menu items with their tags
    cur.execute("""
        SELECT item_id, restaurant_id, price, discount, description
        FROM menu_item
        WHERE status = 'available'
    """)
    rows = []
    for item_id, rid, price, discount, desc in cur.fetchall():
        desc = desc or ""
        tag_text = ""
        low = desc.lower()
        if "tags:" in low:
            tag_text = low.split("tags:", 1)[1].replace(",", " ").strip()
        rows.append(ItemRow(int(item_id), int(rid), float(price), float(discount or 0.0), tag_text))
    return rows


def group_items_by_restaurant(items: List[ItemRow]) -> Dict[int, List[ItemRow]]:
    # Group items by restaurant_id for fast sampling
    m: Dict[int, List[ItemRow]] = {}
    for it in items:
        m.setdefault(it.restaurant_id, []).append(it)
    return m


def choose_user_profile_tags(all_tags: List[str]) -> List[str]:
    # Assign 1-3 long-term preference tags to a user
    k = random.choice([1, 2, 2, 3])
    return random.sample(all_tags, k)


def score_item_for_tags(item: ItemRow, desired_tags: List[str]) -> float:
    # Compute a simple matching score based on tag overlap and discount
    score = 0.0
    text = item.tag_text
    for t in desired_tags:
        if t in text:
            score += 1.0
    score += 0.2 * item.discount
    return score

def weighted_sample_items(candidates: List[ItemRow], desired_tags: List[str], k: int) -> List[ItemRow]:
    # Sample k items without replacement using tag-match based weights
    if not candidates:
        return []

    weights = []
    for it in candidates:
        w = 0.1 + score_item_for_tags(it, desired_tags)
        weights.append(w)

    picked: List[ItemRow] = []
    pool = candidates[:]
    wpool = weights[:]

    for _ in range(min(k, len(pool))):
        total = sum(wpool)
        r = random.random() * total
        acc = 0.0
        idx = 0
        for i, w in enumerate(wpool):
            acc += w
            if acc >= r:
                idx = i
                break
        picked.append(pool.pop(idx))
        wpool.pop(idx)

    return picked


def insert_order(cur, user_id: int, restaurant_id: int, status: str, order_time: datetime) -> int:
    # Insert a row into orders and return the new order_id
    cur.execute(
        """
        INSERT INTO orders (user_id, restaurant_id, total_price, status, order_time)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (user_id, restaurant_id, 0.0, status, order_time.strftime("%Y-%m-%d %H:%M:%S")),
    )
    return int(cur.lastrowid)


def insert_order_items(cur, order_id: int, items: List[ItemRow]) -> float:
    # Insert rows into order_item and return computed total_price
    total = 0.0
    for it in items:
        qty = random.choice([1, 1, 1, 2])
        price_after_discount = float(it.price) * (1.0 - float(it.discount or 0.0))
        line_total = price_after_discount * qty
        total += line_total

        cur.execute(
            """
            INSERT INTO order_item (order_id, item_id, quantity)
            VALUES (%s, %s, %s)
            """,
            (order_id, it.item_id, qty),
        )
    return float(total)


def update_order_total(cur, order_id: int, total_price: float) -> None:
    # Update total_price after inserting order items
    cur.execute(
        "UPDATE orders SET total_price = %s WHERE order_id = %s",
        (round(total_price, 2), order_id),
    )


def main():
    num_users_to_simulate = 300
    orders_per_user = 20
    items_per_order_min = 1
    items_per_order_max = 4

    delivered_ratio = 0.90

    conn = connect_db()
    cur = conn.cursor()

    try:
        user_ids = fetch_customer_user_ids(cur)
        items = fetch_items(cur)
        if not user_ids or not items:
            raise RuntimeError("Missing users or menu items in the database.")

        by_rest = group_items_by_restaurant(items)
        restaurants = sorted(by_rest.keys())

        all_tags = ["italian", "japanese", "chinese", "indian", "comfort", "healthy", "spicy", "sweet"]

        sim_users = random.sample(user_ids, min(num_users_to_simulate, len(user_ids)))
        user_profiles = {uid: choose_user_profile_tags(all_tags) for uid in sim_users}

        now = datetime.now()

        order_count = 0
        for uid in sim_users:
            long_term = user_profiles[uid]

            for j in range(orders_per_user):
                mood = random.choice(MOODS)
                mood_tags = MOOD_TO_TAGS.get(mood, [])

                desired_tags = list(set(long_term + mood_tags))

                rid = random.choice(restaurants)
                cand = by_rest.get(rid, [])

                n_items = random.randint(items_per_order_min, items_per_order_max)
                picked = weighted_sample_items(cand, desired_tags, n_items)

                if not picked:
                    continue

                status = "delivered" if random.random() < delivered_ratio else random.choice(["pending", "preparing"])

                order_time = now - timedelta(days=random.randint(1, 120), minutes=random.randint(0, 1440))

                order_id = insert_order(cur, uid, rid, status, order_time)
                total = insert_order_items(cur, order_id, picked)
                update_order_total(cur, order_id, total)

                order_count += 1
                if order_count % 500 == 0:
                    conn.commit()

        conn.commit()
        print(f"Done. Inserted synthetic orders: {order_count}")

    finally:
        cur.close()
        conn.close()


if __name__ == "__main__":
    main()
