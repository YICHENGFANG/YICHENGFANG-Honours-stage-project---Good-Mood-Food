import pandas as pd
import mysql.connector
from config import DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME


def main():
    # Establish a connection to the MySQL database
    conn = mysql.connector.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
    )

    try:
        cursor = conn.cursor()

        # Check row counts for core tables used in the recommender system
        tables = [
            "user",
            "restaurant",
            "menu_item",
            "orders",
            "order_item",
            "recommendation_log",
        ]

        for table in tables:
            cursor.execute(f"SELECT COUNT(*) FROM `{table}`")
            count = cursor.fetchone()[0]
            print(f"{table}: {count}")

        # Retrieve a small sample of menu items for schema verification
        menu_df = pd.read_sql(
            """
            SELECT
                item_id,
                restaurant_id,
                name,
                price,
                status,
                discount,
                description
            FROM menu_item
            LIMIT 3
            """,
            conn,
        )
        print("\nmenu_item sample:")
        print(menu_df)

        # Retrieve a small sample of recent orders for schema verification
        orders_df = pd.read_sql(
            """
            SELECT
                order_id,
                user_id,
                restaurant_id,
                total_price,
                order_time,
                status
            FROM orders
            ORDER BY order_id DESC
            LIMIT 3
            """,
            conn,
        )
        print("\norders sample:")
        print(orders_df)

    finally:
        # Always close the database connection
        conn.close()


if __name__ == "__main__":
    main()
