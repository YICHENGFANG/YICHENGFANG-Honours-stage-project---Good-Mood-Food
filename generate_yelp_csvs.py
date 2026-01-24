import json
import random
import math
import hashlib
from pathlib import Path
from typing import Optional, Dict, List

import pandas as pd

# Reproducibility
random.seed(42)

# Config: moods and intents used by the recommender UI
MOODS = ["Happy", "Cozy", "Energetic", "Stressed", "Tired", "Bored"]
INTENTS = ["Italian", "Japanese", "Chinese", "Indian", "Comfort", "Healthy", "Spicy", "Sweet"]

# Target restaurant distribution (total = 200)
RESTAURANT_COUNTS = {
    "Italian": 30,
    "Japanese": 25,
    "Chinese": 25,
    "Indian": 25,
    "Comfort": 30,
    "Healthy": 20,
    "Spicy": 25,
    "Sweet": 20,
}

REGION_MODE = "ANY"

# Fixed 20-item templates per intent: 12 mains, 4 sides, 3 drinks, 1 dessert
TEMPLATES: Dict[str, Dict[str, List[str]]] = {
    "Italian": {
        "main": [
            "Margherita Pizza", "Pepperoni Pizza", "Quattro Formaggi Pizza", "Spaghetti Bolognese",
            "Carbonara Pasta", "Arrabbiata Penne", "Lasagna", "Chicken Alfredo", "Pesto Penne",
            "Seafood Linguine", "Mushroom Risotto", "Caprese Salad",
        ],
        "side": ["Garlic Bread", "Bruschetta", "Caesar Side Salad", "Olive Mix"],
        "drink": ["Sparkling Water", "Lemonade", "Iced Tea"],
        "dessert": ["Tiramisu"],
    },
    "Japanese": {
        "main": [
            "Tonkotsu Ramen", "Shoyu Ramen", "Chicken Katsu Curry", "Salmon Sushi Set", "Tuna Sushi Set",
            "Chicken Teriyaki Bowl", "Beef Gyudon", "Vegetable Donburi", "Spicy Miso Ramen", "Sushi Burrito",
            "Soba Noodles", "Seaweed Salad",
        ],
        "side": ["Edamame", "Gyoza Dumplings", "Miso Soup", "Takoyaki"],
        "drink": ["Green Tea", "Ramune Soda", "Iced Matcha"],
        "dessert": ["Mochi Ice Cream"],
    },
    "Chinese": {
        "main": [
            "Kung Pao Chicken", "Sweet & Sour Chicken", "Beef Chow Mein", "Vegetable Chow Mein", "Mapo Tofu",
            "Sichuan Hot Pot Bowl", "Char Siu Fried Rice", "Egg Fried Rice", "Dan Dan Noodles",
            "Wonton Noodle Soup", "Peking Duck Wrap", "Stir-fry Greens",
        ],
        "side": ["Spring Rolls", "Dumplings", "Cucumber Salad", "Prawn Crackers"],
        "drink": ["Jasmine Tea", "Soy Milk", "Iced Lemon Tea"],
        "dessert": ["Egg Tart"],
    },
    "Indian": {
        "main": [
            "Chicken Tikka Masala", "Butter Chicken", "Lamb Rogan Josh", "Chana Masala", "Palak Paneer",
            "Paneer Tikka", "Biryani", "Dal Tadka", "Vindaloo Curry", "Tandoori Chicken", "Korma Curry",
            "Mixed Veg Thali",
        ],
        "side": ["Garlic Naan", "Plain Naan", "Samosa", "Onion Bhaji"],
        "drink": ["Mango Lassi", "Masala Chai", "Sparkling Water"],
        "dessert": ["Gulab Jamun"],
    },
    "Comfort": {
        "main": [
            "Classic Cheeseburger", "Double Smash Burger", "Fried Chicken Burger", "BBQ Pulled Pork Burger",
            "Fish & Chips", "Buttermilk Fried Chicken", "Mac & Cheese", "Loaded Fries Bowl",
            "Pepperoni Pizza Slice", "Chicken Wrap", "Breakfast Burrito", "Grilled Cheese Melt",
        ],
        "side": ["Fries", "Onion Rings", "Coleslaw", "Chicken Nuggets"],
        "drink": ["Cola", "Milkshake", "Iced Tea"],
        "dessert": ["Brownie"],
    },
    "Healthy": {
        "main": [
            "Chicken Protein Bowl", "Salmon Protein Bowl", "Tofu Buddha Bowl", "Avocado Quinoa Salad",
            "Greek Salad", "Chicken Caesar Salad", "Poke Bowl", "Veggie Wrap", "Lentil Soup",
            "Grilled Chicken Plate", "Falafel Bowl", "Seasonal Fruit Bowl",
        ],
        "side": ["Side Salad", "Hummus & Veg Sticks", "Soup Cup", "Yogurt Cup"],
        "drink": ["Still Water", "Fresh Orange Juice", "Kombucha"],
        "dessert": ["Fruit Parfait"],
    },
    "Spicy": {
        "main": [
            "Spicy Chicken Wings Plate", "Korean Spicy Fried Chicken", "Thai Green Curry", "Thai Red Curry",
            "Spicy Beef Burrito", "Spicy Tuna Bowl", "Sichuan Chili Noodles", "Spicy Ramen",
            "Jalapeño Burger", "Hot Chicken Sandwich", "Spicy Tofu Stir-fry", "Chili Con Carne",
        ],
        "side": ["Chili Fries", "Kimchi", "Spicy Pickles", "Nachos"],
        "drink": ["Iced Lemonade", "Cola", "Sparkling Water"],
        "dessert": ["Churros"],
    },
    "Sweet": {
        "main": [
            "Nutella Crepe", "Pancake Stack", "French Toast", "Waffle & Ice Cream", "Bubble Tea (Milk)",
            "Bubble Tea (Fruit)", "Acai Bowl", "Chocolate Croissant", "Cinnamon Roll", "Cheesecake Slice",
            "Chocolate Cake Slice", "Cookie Box",
        ],
        "side": ["Fruit Cup", "Extra Cream", "Extra Syrup", "Mixed Berries"],
        "drink": ["Hot Chocolate", "Latte", "Iced Coffee"],
        "dessert": ["Gelato Cup"],
    },
}


def price_for(item_kind: str, price_tier: int) -> float:
    """Generate a realistic GBP-like price using fixed ranges and common endings."""
    ranges = {
        ("main", 1): (9, 13), ("main", 2): (12, 18), ("main", 3): (16, 22),
        ("side", 1): (4, 7), ("side", 2): (5, 8), ("side", 3): (6, 9),
        ("drink", 1): (2, 4), ("drink", 2): (3, 5), ("drink", 3): (4, 6),
        ("dessert", 1): (4, 6), ("dessert", 2): (5, 7), ("dessert", 3): (6, 8),
    }
    low, high = ranges[(item_kind, price_tier)]
    base = random.uniform(low, high)
    ending = random.choice([0.49, 0.99])
    return round(math.floor(base) + ending, 2)


def mood_affinity(intent: str) -> str:
    """Sample a mood label that is plausible for a given intent (for controlled experiments)."""
    mapping = {
        "Italian": ["Cozy", "Happy", "Energetic", "Stressed", "Tired", "Bored"],
        "Japanese": ["Energetic", "Cozy", "Happy", "Bored", "Stressed", "Tired"],
        "Chinese": ["Cozy", "Tired", "Happy", "Stressed", "Bored", "Energetic"],
        "Indian": ["Cozy", "Stressed", "Happy", "Tired", "Bored", "Energetic"],
        "Comfort": ["Cozy", "Tired", "Stressed", "Bored", "Happy"],
        "Healthy": ["Energetic", "Happy", "Cozy", "Bored"],
        "Spicy": ["Stressed", "Bored", "Happy", "Energetic", "Tired"],
        "Sweet": ["Happy", "Cozy", "Bored", "Stressed", "Tired"],
    }
    return random.choice(mapping[intent])


def map_intent_from_categories(categories: str) -> Optional[str]:
    """Map Yelp category strings to the project's 8 intent labels."""
    if not categories:
        return None
    c = categories.lower()

    if "italian" in c or "pizza" in c or "pasta" in c:
        return "Italian"
    if "japanese" in c or "sushi" in c or "ramen" in c:
        return "Japanese"
    if "chinese" in c or "dim sum" in c or "szechuan" in c or "sichuan" in c:
        return "Chinese"
    if "indian" in c or "curry" in c:
        return "Indian"
    if "health" in c or "salad" in c or "vegan" in c or "vegetarian" in c:
        return "Healthy"
    if "dessert" in c or "bakery" in c or "ice cream" in c or "bubble tea" in c:
        return "Sweet"
    if "spicy" in c or "thai" in c or "korean" in c or "mexican" in c:
        return "Spicy"
    if "burger" in c or "fried chicken" in c or "comfort" in c or "american" in c:
        return "Comfort"

    return None


def is_uk_business(b: dict) -> bool:
    """Heuristic UK filter using optional country/state fields and postcode patterns."""
    if REGION_MODE != "UK":
        return True

    state = (b.get("state") or "").upper()
    country = (b.get("country") or "").upper()
    postal = (b.get("postal_code") or "").upper()
    city = (b.get("city") or "").lower()

    uk_postcode_like = any(ch.isalpha() for ch in postal) and any(ch.isdigit() for ch in postal)

    uk_cities = {
        "london", "manchester", "birmingham", "leeds", "liverpool", "edinburgh", "glasgow",
        "bristol", "sheffield", "cardiff", "nottingham", "newcastle",
    }

    return (
        country in {"GB", "UK", "UNITED KINGDOM"}
        or state in {"ENG", "SCT", "WLS", "NIR"}
        or uk_postcode_like
        or city in uk_cities
    )


def main() -> None:
    """Load Yelp business data, sample restaurants by intent, then generate menu items and users."""
    business_path = Path("yelp_academic_dataset_business.json")
    if not business_path.exists():
        raise FileNotFoundError("yelp_academic_dataset_business.json was not found in the script directory.")

    # Load and filter businesses
    businesses: List[dict] = []
    with business_path.open("r", encoding="utf-8") as f:
        for line in f:
            b = json.loads(line)

            if not is_uk_business(b):
                continue

            if b.get("is_open", 1) == 0:
                continue

            cats = b.get("categories") or ""

            # Keep restaurant/food-related businesses
            if "restaurant" not in cats.lower() and "food" not in cats.lower():
                continue

            intent = map_intent_from_categories(cats)
            if intent is None:
                continue

            businesses.append({
                "business_id": b.get("business_id"),
                "name": (b.get("name") or "").strip(),
                "city": (b.get("city") or "").strip(),
                "postal_code": (b.get("postal_code") or "").strip(),
                "stars": float(b.get("stars") or 4.0),
                "review_count": int(b.get("review_count") or 0),
                "categories": cats,
                "primary_intent": intent,
            })

    if not businesses:
        raise RuntimeError(
            "No businesses matched the current filters. "
            "If your dataset is not UK-heavy, set REGION_MODE = 'ANY'."
        )

    # Sample 200 restaurants according to the target distribution
    picked: List[dict] = []
    for intent, cnt in RESTAURANT_COUNTS.items():
        pool = [b for b in businesses if b["primary_intent"] == intent and b["name"]]
        if len(pool) < cnt:
            raise RuntimeError(
                f"Not enough businesses for intent={intent}. Needed {cnt}, found {len(pool)}. "
                "You can set REGION_MODE='ANY' or adjust mapping/counts."
            )

        # Prefer businesses with more reviews for realism
        pool = sorted(pool, key=lambda x: x["review_count"], reverse=True)
        picked.extend(random.sample(pool[: max(cnt * 10, cnt)], cnt))

    # Generate synthetic users (owners aligned with restaurant IDs, plus customers)
    owners = []
    for i in range(1, 201):
        owners.append({
            "username": f"owner_{i:03d}",
            "email": f"owner_{i:03d}@example.com",
            "password_hash": hashlib.sha256(f"owner_{i:03d}_pw".encode()).hexdigest(),
            "user_type": "restaurant",
        })

    customers = []
    for i in range(1, 1001):
        customers.append({
            "username": f"user_{i:04d}",
            "email": f"user_{i:04d}@example.com",
            "password_hash": hashlib.sha256(f"user_{i:04d}_pw".encode()).hexdigest(),
            "user_type": "customer",
        })

    users_df = pd.DataFrame(owners + customers)

    # Create restaurant rows (owner_id 1..200 aligned with restaurant_id 1..200)
    restaurants = []
    for rid, b in enumerate(picked, start=1):
        postal_prefix = (b["postal_code"].split(" ")[0] if b["postal_code"] else "").strip()
        address = (b["city"] + (" " + postal_prefix if postal_prefix else "")).strip()

        restaurants.append({
            "restaurant_id": rid,
            "owner_id": rid,
            "name": b["name"],
            "address": address,
            "phone": "",
            "rating": round(float(b["stars"]), 2),
            "primary_intent": b["primary_intent"],
            "yelp_business_id": b["business_id"],
        })

    restaurants_df = pd.DataFrame(restaurants)

    # Generate 20 menu items per restaurant
    menu_rows = []
    item_id = 0
    for r in restaurants:
        intent = r["primary_intent"]

        # Assign a price tier per restaurant (cheap/mid/high)
        tier = random.choices([1, 2, 3], weights=[0.4, 0.45, 0.15])[0]
        tpl = TEMPLATES[intent]

        # Fixed ordering ensures consistent 20 items per restaurant
        items = []
        items += [("main", name) for name in tpl["main"]]
        items += [("side", name) for name in tpl["side"]]
        items += [("drink", name) for name in tpl["drink"]]
        items += [("dessert", tpl["dessert"][0])]
        assert len(items) == 20

        for kind, dish in items:
            item_id += 1
            mood = mood_affinity(intent)
            kind_tag = {"main": "Main", "side": "Side", "drink": "Drink", "dessert": "Dessert"}[kind]

            # Encode semantic tags into description for downstream parsing
            tags = [intent, kind_tag, mood]
            description = f"{dish}. tags:{','.join(tags)}"

            price = price_for(kind, tier)

            # Random promotions to support discount experiments
            discount = 0.0
            if random.random() < 0.2 and kind in ("main", "side"):
                discount = random.choice([0.05, 0.10, 0.15, 0.20])

            menu_rows.append({
                "item_id": item_id,
                "restaurant_id": r["restaurant_id"],
                "name": dish,
                "description": description,
                "price": price,
                "status": "available",
                "discount": round(discount, 2),
            })

    menu_df = pd.DataFrame(menu_rows)

    # Write 6 CSV files: full and import-friendly variants
    users_df.to_csv("users.csv", index=False)
    users_df.to_csv("users_import.csv", index=False)

    restaurants_df.to_csv("restaurants.csv", index=False)
    restaurants_df[["owner_id", "name", "address", "phone", "rating"]].to_csv("restaurants_import.csv", index=False)

    menu_df.to_csv("menu_items.csv", index=False)
    menu_df[["restaurant_id", "name", "description", "price", "status", "discount"]].to_csv("menu_items_import.csv", index=False)

    print("Done. Generated:")
    print("users.csv, users_import.csv, restaurants.csv, restaurants_import.csv, menu_items.csv, menu_items_import.csv")


if __name__ == "__main__":
    main()
