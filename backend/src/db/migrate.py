import json
import os
import sys

sys.path.append(os.path.join(os.path.dirname(__file__), "../../.."))

from backend.src.db.supabase_client import supabase

DATA_FILE = os.path.join(os.path.dirname(__file__), "../data/products.json")


def migrate():
    with open(DATA_FILE, "r") as f:
        products = json.load(f)

    # Remove the id field — Supabase generates its own
    clean = []
    for p in products:
        clean.append({
            "title": p["title"],
            "price": p["price"],
            "store": p["store"],
            "image_url": p.get("image_url", ""),
            "product_url": p["product_url"],
            "availability": p.get("availability", "In Stock"),
        })

    # Insert in batches of 50
    batch_size = 50
    total = 0
    for i in range(0, len(clean), batch_size):
        batch = clean[i:i + batch_size]
        result = supabase.table("products").upsert(batch, on_conflict="product_url").execute()
        total += len(batch)
        print(f"Inserted {total}/{len(clean)} products")

    print(f"Migration complete. {len(clean)} products in Supabase.")


if __name__ == "__main__":
    migrate()