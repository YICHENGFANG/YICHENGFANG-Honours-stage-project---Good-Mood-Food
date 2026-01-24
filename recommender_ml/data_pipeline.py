import re
import pandas as pd
from sqlalchemy import create_engine
from config import DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME

TAG_RE = re.compile(r"tags:([^\n\r]+)", re.IGNORECASE)


def make_engine():
    # Build a SQLAlchemy engine for stable pandas SQL reads
    pwd = DB_PASSWORD.replace("@", "%40")
    url = f"mysql+pymysql://{DB_USER}:{pwd}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    return create_engine(url)


def extract_tags(description: str) -> str:
    # Extract the tag substring after "tags:" and normalize separators
    if not isinstance(description, str) or not description:
        return ""
    m = TAG_RE.search(description)
    if not m:
        return ""
    return m.group(1).replace(",", " ").strip().lower()


def load_items(engine) -> pd.DataFrame:
    # Load menu items and derive a normalized tag_text feature
    df = pd.read_sql(
        """
        SELECT item_id, restaurant_id, name, description, price, status, discount
        FROM menu_item
        """,
        engine,
    )
    df["item_id"] = df["item_id"].astype(int)
    df["restaurant_id"] = df["restaurant_id"].astype(int)
    df["tag_text"] = df["description"].apply(extract_tags)
    return df


def load_interactions(engine) -> pd.DataFrame:
    # Build implicit-feedback interactions from delivered orders only
    df = pd.read_sql(
        """
        SELECT
            o.user_id,
            oi.item_id,
            SUM(oi.quantity) AS qty,
            MAX(o.order_time) AS last_time
        FROM orders o
        JOIN order_item oi ON o.order_id = oi.order_id
        WHERE o.status = 'delivered'
        GROUP BY o.user_id, oi.item_id
        """,
        engine,
    )
    if df.empty:
        return df

    df["user_id"] = df["user_id"].astype(int)
    df["item_id"] = df["item_id"].astype(int)
    df["qty"] = df["qty"].astype(float)
    df["last_time"] = pd.to_datetime(df["last_time"])
    return df


def time_split(interactions: pd.DataFrame, test_ratio: float = 0.2) -> tuple[pd.DataFrame, pd.DataFrame]:
    # Split interactions by time using a global cutoff timestamp
    if interactions.empty:
        return interactions.copy(), interactions.copy()

    interactions = interactions.sort_values("last_time").reset_index(drop=True)
    cut = int((1.0 - test_ratio) * len(interactions))
    cut = max(1, min(cut, len(interactions) - 1))

    cutoff_time = interactions.loc[cut, "last_time"]
    train = interactions[interactions["last_time"] < cutoff_time].copy()
    test = interactions[interactions["last_time"] >= cutoff_time].copy()
    return train, test


def dataset_stats(items: pd.DataFrame, interactions: pd.DataFrame) -> dict:
    # Compute basic dataset statistics for reporting
    n_users = int(interactions["user_id"].nunique()) if not interactions.empty else 0
    n_items = int(items["item_id"].nunique()) if not items.empty else 0
    n_inter = int(len(interactions))

    density = 0.0
    if n_users > 0 and n_items > 0:
        density = n_inter / (n_users * n_items)

    avg_inter_per_user = 0.0
    if n_users > 0:
        avg_inter_per_user = n_inter / n_users

    avg_inter_per_item = 0.0
    if n_items > 0:
        avg_inter_per_item = n_inter / n_items

    return {
        "n_users": n_users,
        "n_items": n_items,
        "n_interactions": n_inter,
        "density": float(density),
        "sparsity": float(1.0 - density) if n_users > 0 and n_items > 0 else 0.0,
        "avg_interactions_per_user": float(avg_inter_per_user),
        "avg_interactions_per_item": float(avg_inter_per_item),
    }


def main():
    engine = make_engine()

    items = load_items(engine)
    interactions = load_interactions(engine)

    train, test = time_split(interactions, test_ratio=0.2)

    print("=== Items ===")
    print(items.head(3)[["item_id", "restaurant_id", "name", "price", "discount", "tag_text"]])

    print("\n=== Interactions (all) ===")
    print(interactions.sort_values("last_time").tail(5))

    print("\n=== Split sizes ===")
    print(f"train: {len(train)}  test: {len(test)}")

    print("\n=== Dataset stats (all interactions) ===")
    stats = dataset_stats(items, interactions)
    for k, v in stats.items():
        print(f"{k}: {v}")

    # Save intermediate artifacts for later phases
    items.to_parquet("items.parquet", index=False)
    interactions.to_parquet("interactions.parquet", index=False)
    train.to_parquet("train.parquet", index=False)
    test.to_parquet("test.parquet", index=False)
    print("\nSaved: items.parquet, interactions.parquet, train.parquet, test.parquet")


if __name__ == "__main__":
    main()
