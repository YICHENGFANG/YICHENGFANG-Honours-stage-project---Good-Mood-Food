import json
import random
from dataclasses import dataclass
from typing import Dict, List, Tuple

import mysql.connector


random.seed(42)

MOODS = ["Happy", "Cozy", "Energetic", "Stressed", "Tired", "Bored"]

# Intent labels are embedded in menu_item.description as tags.
INTENTS = ["Italian", "Japanese", "Chinese", "Indian", "Comfort", "Healthy", "Spicy", "Sweet"]

# Mood -> preferred intents (a simple, explainable prior)
MOOD_TO_INTENTS: Dict[str, List[str]] = {
    "Happy": ["Sweet", "Italian", "Japanese", "Comfort"],
    "Cozy": ["Italian", "Comfort", "Chinese", "Sweet"],
    "Energetic": ["Healthy", "Japanese", "Spicy", "Indian"],
    "Stressed": ["Comfort", "Spicy", "Sweet", "Indian"],
    "Tired": ["Comfort", "Chinese", "Italian", "Sweet"],
    "Bored": ["Spicy", "Japanese", "Sweet", "Chinese"],
}


@dataclass
class DbConfig:
    host: str
    user: str
    password: str
    database: str
    port: int = 3306


def connect_db(cfg: DbConfig):
    # Create a MySQL connection using mysql-connector.
    return mysql.connector.connect(
        host=cfg.host,
        user=cfg.user,
        password=cfg.password,
        database=cfg.database,
        port=cfg.port,
        autocommit=False,
    )


def fetch_customer_user_ids(cur) -> List[int]:
    # Use customer users only (avoid restaurant owners).
    cur.execute("""
        SELECT user_id
        FROM `user`
        WHERE user_type = 'customer'
        ORDER BY user_id
    """)
    return [row[0] for row in cur.fetchall()]


def fetch_all_item_ids(cur) -> List[int]:
    # Fetch all menu item ids for fallback sampling.
    cur.execute("SELECT item_id FROM menu_item ORDER BY item_id")
    return [row[0] for row in cur.fetchall()]


def fetch_candidate_item_ids(cur, intent: str, mood: str, limit: int = 500) -> List[int]:
    # Select items whose description contains both intent and mood tags.
    # Description format: "... tags:Italian,Main,Happy"
    like_intent = f"%{intent}%"
    like_mood = f"%{mood}%"

    cur.execute(
        """
        SELECT item_id
        FROM menu_item
        WHERE description LIKE %s AND description LIKE %s AND status = 'available'
        ORDER BY item_id
        LIMIT %s
        """,
        (like_intent, like_mood, limit),
    )
    return [row[0] for row in cur.fetchall()]


def choose_intent(mood: str) -> str:
    # Sample an intent based on mood preference list.
    prefs = MOOD_TO_INTENTS.get(mood, INTENTS)
    return random.choice(prefs)


def sigmoid(x: float) -> float:
    # Numerically-stable sigmoid for probability shaping.
    if x >= 0:
        z = pow(2.718281828, -x)
        return 1 / (1 + z)
    z = pow(2.718281828, x)
    return z / (1 + z)


def click_probability(rank_pos: int, match_strength: float) -> float:
    # Higher rank => higher probability. match_strength in [0,1].
    # This is an explainable behavioral model for offline simulation.
    base = 0.55 * (1.0 / (rank_pos ** 0.7))
    p = base * (0.6 + 0.8 * match_strength)
    return max(0.01, min(0.95, p))


def order_probability(clicked: int, match_strength: float) -> float:
    # Orders are a subset of clicks.
    if clicked == 0:
        return 0.0
    p = 0.12 + 0.25 * match_strength
    return max(0.01, min(0.60, p))


def generate_one_recommendation(
    user_id: int,
    mood: str,
    intent: str,
    k: int,
    candidates: List[int],
    all_items: List[int],
) -> Tuple[List[Dict], List[Dict]]:
    # Build K ranked items; ensure no duplicates for unique constraints.
    items: List[int] = []

    if len(candidates) >= k:
        items = random.sample(candidates, k)
        match_strength = 1.0
    else:
        # If not enough matched candidates, mix matched + random items.
        items = candidates[:]
        remaining = k - len(items)
        filler = random.sample(all_items, remaining)
        items.extend(filler)
        match_strength = 0.7

    # Create ranked list with scores and simulated outcomes.
    rec_items_json: List[Dict] = []
    rec_items_rows: List[Dict] = []

    for idx, item_id in enumerate(items, start=1):
        # Score is a simulated model score; higher ranks tend to get higher scores.
        score = max(0.0, min(1.0, random.gauss(0.75 - 0.03 * (idx - 1), 0.08)))
        p_click = click_probability(idx, match_strength)
        clicked = 1 if random.random() < p_click else 0
        p_order = order_probability(clicked, match_strength)
        ordered = 1 if random.random() < p_order else 0

        rec_items_json.append({"item_id": item_id, "rank": idx, "score": round(score, 4)})
        rec_items_rows.append({
            "user_id": user_id,
            "item_id": item_id,
            "rank_pos": idx,
            "score": round(score, 4),
            "clicked": clicked,
            "ordered": ordered,
        })

    recommended_items_payload = {
        "mood": mood,
        "intent": intent,
        "items": rec_items_json
    }

    return recommended_items_payload, rec_items_rows


def main():
    cfg = DbConfig(
        host="127.0.0.1",
        user="root",
        password="Fyc000000*",
        database="food_recommendation",
        port=3306,
    )

    # Generation parameters
    num_recommendations = 2000   # total recommendation sessions
    top_k = 10                   # items per session
    algorithm_used = "mood_rule_v1"

    conn = connect_db(cfg)
    cur = conn.cursor()

    try:
        user_ids = fetch_customer_user_ids(cur)
        if not user_ids:
            raise RuntimeError("No customer users found in `user` table.")

        all_items = fetch_all_item_ids(cur)
        if not all_items:
            raise RuntimeError("No menu items found in menu_item table.")

        # clear existing logs for a clean rerun.
        cur.execute("DELETE FROM recommendation_log_item")
        cur.execute("DELETE FROM recommendation_log")
        conn.commit()

        for _ in range(num_recommendations):
            user_id = random.choice(user_ids)
            mood = random.choice(MOODS)
            intent = choose_intent(mood)

            candidates = fetch_candidate_item_ids(cur, intent=intent, mood=mood, limit=800)
            rec_json, rec_rows = generate_one_recommendation(
                user_id=user_id,
                mood=mood,
                intent=intent,
                k=top_k,
                candidates=candidates,
                all_items=all_items,
            )

            # Insert into recommendation_log first to get rec_id.
            cur.execute(
                """
                INSERT INTO recommendation_log (user_id, recommended_items, algorithm_used)
                VALUES (%s, %s, %s)
                """,
                (user_id, json.dumps(rec_json), algorithm_used),
            )
            rec_id = cur.lastrowid

            # Insert ranked items into recommendation_log_item.
            for row in rec_rows:
                cur.execute(
                    """
                    INSERT INTO recommendation_log_item
                        (rec_id, user_id, item_id, algorithm_used, rank_pos, score, clicked, ordered)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        rec_id,
                        row["user_id"],
                        row["item_id"],
                        algorithm_used,
                        row["rank_pos"],
                        row["score"],
                        row["clicked"],
                        row["ordered"],
                    ),
                )

            # Commit periodically for performance.
            if rec_id % 200 == 0:
                conn.commit()

        conn.commit()

        # Quick sanity checks.
        cur.execute("SELECT COUNT(*) FROM recommendation_log")
        log_cnt = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM recommendation_log_item")
        item_cnt = cur.fetchone()[0]
        print(f"Done. recommendation_log rows: {log_cnt}, recommendation_log_item rows: {item_cnt}")

    finally:
        cur.close()
        conn.close()


if __name__ == "__main__":
    main()