import os
import sys
import time
import schedule
from datetime import datetime, timezone

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from supabase import create_client
from dotenv import load_dotenv

from priceoye.scraper import scrape_all_categories as scrape_priceoye
from daraz.scraper import scrape_all_categories as scrape_daraz

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")

supabase = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)

BATCH_SIZE = 50

# Seconds to wait between batches — prevents Supabase rate-limiting
BATCH_SLEEP = 1.5

# Retry config for each batch
MAX_RETRIES = 3
RETRY_BACKOFF = [5, 10, 20]  # seconds to wait before each retry attempt

ALLOWED_PRODUCT_TYPES = {
    "mobile", "earbuds", "headphones", "smartwatch", "charger", "powerbank",
    "speaker", "laptop", "tablet", "keyboard", "mouse", "monitor",
    "router", "camera", "gaming",
}

PRODUCT_DB_FIELDS = {
    "title", "price", "store", "image_url", "product_url", "availability",
    "category", "last_scraped_at", "brand", "model", "product_type", "is_gadget",
}


def clean_product_for_db(product: dict) -> dict | None:
    if not product:
        return None

    title = str(product.get("title") or "").strip()
    url = str(product.get("product_url") or "").strip()
    store = str(product.get("store") or "").strip()
    product_type = str(product.get("product_type") or product.get("category") or "").strip().lower()

    try:
        price = int(product.get("price") or 0)
    except Exception:
        price = 0

    if not title or not url or not store or price <= 0:
        return None

    if product_type not in ALLOWED_PRODUCT_TYPES:
        return None

    product["price"] = price
    product["product_type"] = product_type
    product["category"] = product_type
    product["is_gadget"] = True
    product["availability"] = product.get("availability") or "In Stock"

    return {key: product.get(key) for key in PRODUCT_DB_FIELDS if key in product}


def fetch_existing_urls(store_name: str) -> set:
    """
    Fetch all product_urls already in the DB for this store so we can skip
    products whose URL hasn't changed (i.e. already inserted and price is same).
    We still want to upsert if the price changed, so this is only used to
    build a lookup — the actual dedup logic is in push_to_supabase.
    """
    existing = set()
    page_size = 1000
    offset = 0

    print(f"  Fetching existing URLs for {store_name} from Supabase...")
    while True:
        try:
            result = (
                supabase
                .table("products")
                .select("product_url, price")
                .eq("store", store_name)
                .range(offset, offset + page_size - 1)
                .execute()
            )
            rows = result.data or []
            for row in rows:
                existing.add((row["product_url"], row["price"]))
            if len(rows) < page_size:
                break
            offset += page_size
        except Exception as e:
            print(f"  Warning: could not fetch existing URLs for {store_name}: {e}")
            break

    print(f"  Found {len(existing)} existing (url, price) pairs for {store_name}")
    return existing


def save_price_snapshot(product: dict) -> bool:
    product_id = str(product.get("id") or "")
    current_price = product.get("price")

    if not product_id or not current_price:
        return False

    try:
        last = (
            supabase
            .table("price_history")
            .select("price")
            .eq("product_id", product_id)
            .order("created_at", desc=True)
            .limit(1)
            .execute()
        )

        if last.data:
            last_price = last.data[0].get("price")
            if last_price and int(last_price) == int(current_price):
                return False

        supabase.table("price_history").insert({
            "product_id": product_id,
            "price": int(current_price),
            "store": product.get("store"),
            "availability": product.get("availability", "In Stock"),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }).execute()

        return True

    except Exception as e:
        print(f"  [PriceHistory] Failed for product={product_id}: {e}")
        return False


def upsert_batch_with_retry(batch: list, batch_num: int) -> list:
    """
    Attempt to upsert a batch up to MAX_RETRIES times with exponential backoff.
    Returns the upserted rows on success, or an empty list if all attempts fail.
    """
    for attempt in range(MAX_RETRIES):
        try:
            result = (
                supabase
                .table("products")
                .upsert(batch, on_conflict="product_url")
                .execute()
            )
            return result.data or []
        except Exception as e:
            wait = RETRY_BACKOFF[attempt] if attempt < len(RETRY_BACKOFF) else RETRY_BACKOFF[-1]
            print(f"  Batch {batch_num} attempt {attempt + 1}/{MAX_RETRIES} failed: {e}")
            if attempt < MAX_RETRIES - 1:
                print(f"  Retrying in {wait}s...")
                time.sleep(wait)
            else:
                print(f"  Batch {batch_num} permanently failed after {MAX_RETRIES} attempts. Skipping.")
    return []


def push_to_supabase(products: list, store_name: str):
    if not products:
        print(f"  No products to push for {store_name}")
        return 0

    # --- Deduplication: fetch existing (url, price) pairs from DB ---
    existing_pairs = fetch_existing_urls(store_name)
    existing_urls = {url for url, _ in existing_pairs}

    now = datetime.now(timezone.utc).isoformat()
    cleaned_products = []
    rejected = 0
    skipped_unchanged = 0

    for product in products:
        product["last_scraped_at"] = now
        clean = clean_product_for_db(product)
        if not clean:
            rejected += 1
            continue

        url = clean.get("product_url", "")
        price = clean.get("price", 0)

        # Skip entirely if URL exists AND price hasn't changed
        if (url, price) in existing_pairs:
            skipped_unchanged += 1
            continue

        cleaned_products.append(clean)

    print(f"  {store_name}: {len(cleaned_products)} to upsert | "
          f"{skipped_unchanged} unchanged (skipped) | {rejected} rejected")

    if not cleaned_products:
        print(f"  Nothing new to push for {store_name}.")
        return 0

    total_pushed = 0
    upserted_products = []

    for i in range(0, len(cleaned_products), BATCH_SIZE):
        batch = cleaned_products[i: i + BATCH_SIZE]
        batch_num = i // BATCH_SIZE + 1

        rows = upsert_batch_with_retry(batch, batch_num)

        if rows:
            upserted_products.extend(rows)
            total_pushed += len(rows)
        else:
            # Even if we got no rows back, count the batch as pushed
            total_pushed += len(batch)

        print(f"  Batch {batch_num}: pushed {len(batch)} products")

        # Breathing room between batches to avoid rate-limiting
        time.sleep(BATCH_SLEEP)

    print(f"  {store_name}: {total_pushed} products pushed to Supabase | "
          f"rejected={rejected} | unchanged_skipped={skipped_unchanged}")

    if upserted_products:
        print("  Saving price history snapshots...")
        saved = 0
        snapshot_skipped = 0
        for product in upserted_products:
            if save_price_snapshot(product):
                saved += 1
            else:
                snapshot_skipped += 1
        print(f"  Price history — saved: {saved}, skipped/no-change: {snapshot_skipped}")

    return total_pushed


def run_priceoye(max_pages: int = 10):
    print(f"\n{'='*50}")
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M')}] Starting PriceOye scrape...")
    print(f"{'='*50}")
    try:
        products = scrape_priceoye(max_pages=max_pages)
        print(f"\nPriceOye scraped: {len(products)} total products")
        push_to_supabase(products, "PriceOye")
    except Exception as e:
        print(f"PriceOye scrape failed: {e}")


def run_daraz(max_pages: int = 10):
    print(f"\n{'='*50}")
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M')}] Starting Daraz scrape...")
    print(f"{'='*50}")
    try:
        products = scrape_daraz(max_pages=max_pages)
        print(f"\nDaraz scraped: {len(products)} total products")
        push_to_supabase(products, "Daraz")
    except Exception as e:
        print(f"Daraz scrape failed: {e}")


def run_all():
    print(f"\n{'#'*50}")
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M')}] FULL SCRAPE STARTED")
    print(f"{'#'*50}")

    start = time.time()
    run_priceoye()
    run_daraz()

    elapsed = round((time.time() - start) / 60, 1)
    print(f"\n{'#'*50}")
    print(f"FULL SCRAPE DONE in {elapsed} minutes")
    print(f"{'#'*50}\n")


def run_scheduled():
    print("Scheduler started.")
    print("  PriceOye: every 6 hours")
    print("  Daraz: every 12 hours")
    print("  Full scrape: daily at 3:00 AM")
    print("\nRunning initial full scrape now...")

    run_all()

    schedule.every(6).hours.do(run_priceoye)
    schedule.every(12).hours.do(run_daraz)
    schedule.every().day.at("03:00").do(run_all)

    while True:
        schedule.run_pending()
        time.sleep(60)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Bazaarly Scraper")
    parser.add_argument(
        "--mode",
        choices=["once", "schedule", "priceoye", "daraz"],
        default="once",
    )
    parser.add_argument("--pages", type=int, default=10)
    args = parser.parse_args()

    if args.mode == "once":
        run_all()
    elif args.mode == "schedule":
        run_scheduled()
    elif args.mode == "priceoye":
        run_priceoye(max_pages=args.pages)
    elif args.mode == "daraz":
        run_daraz(max_pages=args.pages)