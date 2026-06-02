from backend.src.db.supabase_client import supabase
from backend.src.services.price_history_service import save_price_snapshot

BATCH_SIZE = 100

def create_price_snapshots():
    offset = 0
    total_snapshots = 0
    print("Creating price snapshots...")

    while True:
        products_result = (
            supabase
            .table("products")
            .select("*")
            .range(offset, offset + BATCH_SIZE - 1)
            .execute()
        )

        products = products_result.data or []

        if not products:
            break

        for product in products:
            # save_price_snapshot handles checking the last price 
            # and only saves a new row if the price actually changed
            saved = save_price_snapshot(product)
            if saved:
                total_snapshots += 1

        print(f"Processed {offset + len(products)} products...")
        offset += BATCH_SIZE

    print(f"Done. Created {total_snapshots} new price snapshots.")


if __name__ == "__main__":
    create_price_snapshots()