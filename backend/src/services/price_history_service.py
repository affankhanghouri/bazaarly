from datetime import datetime, timezone
from backend.src.db.supabase_client import supabase


def save_price_snapshot(product: dict) -> bool:
    """
    Save a price snapshot for a product only if the price has changed
    since the last snapshot. Call this every time a scraper updates a product.
    """
    product_id = str(product.get("id") or "")
    current_price = product.get("price")
    store = product.get("store")
    availability = product.get("availability", "In Stock")

    if not product_id or not current_price:
        return False

    try:
        # Get the last snapshot for this product
        last = (
            supabase
            .table("price_history")
            .select("price")
            .eq("product_id", product_id)
            .order("created_at", desc=True)
            .limit(1)
            .execute()
        )

        last_price = None
        if last.data:
            last_price = last.data[0].get("price")

        # Only save if price changed or no history exists
        if last_price is not None and int(last_price) == int(current_price):
            return False  # price unchanged, skip

        # Save new snapshot
        snapshot = {
            "product_id": product_id,
            "price": int(current_price),
            "store": store,
            "availability": availability,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        supabase.table("price_history").insert(snapshot).execute()
        return True

    except Exception as e:
        print(f"[PriceHistory] Failed to save snapshot for {product_id}: {e}")
        return False


def save_snapshots_batch(products: list[dict]) -> dict:
    """
    Save price snapshots for a batch of products.
    Returns a summary of how many were saved vs skipped.
    Call this after every scraper run.
    """
    saved = 0
    skipped = 0
    failed = 0

    for product in products:
        try:
            result = save_price_snapshot(product)
            if result:
                saved += 1
            else:
                skipped += 1
        except Exception:
            failed += 1

    print(f"[PriceHistory] Snapshots — saved: {saved}, skipped (no change): {skipped}, failed: {failed}")

    return {
        "saved": saved,
        "skipped": skipped,
        "failed": failed,
    }


def get_price_history(product_id: str) -> list[dict]:
    """
    Get full price history for a product, oldest first.
    Used by the frontend to show price trend charts.
    """
    try:
        result = (
            supabase
            .table("price_history")
            .select("price, store, availability, created_at")
            .eq("product_id", product_id)
            .order("created_at", desc=False)
            .execute()
        )
        return result.data or []
    except Exception as e:
        print(f"[PriceHistory] Failed to get history for {product_id}: {e}")
        return []


def get_price_stats(product_id: str) -> dict:
    """
    Returns useful price stats for a product:
    - lowest price ever
    - highest price ever
    - current price
    - price trend (going up / going down / stable)
    """
    history = get_price_history(product_id)

    if not history:
        return {}

    prices = [int(h["price"]) for h in history]
    current = prices[-1]
    lowest = min(prices)
    highest = max(prices)

    # Trend: compare last 2 snapshots
    if len(prices) >= 2:
        if prices[-1] < prices[-2]:
            trend = "dropping"
        elif prices[-1] > prices[-2]:
            trend = "rising"
        else:
            trend = "stable"
    else:
        trend = "stable"

    return {
        "current_price": current,
        "lowest_ever": lowest,
        "highest_ever": highest,
        "trend": trend,
        "snapshots": len(prices),
    }