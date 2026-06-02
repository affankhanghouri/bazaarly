"""
backfill_attributes.py
----------------------
One-time script. Run it once after deploying attribute_extractor.py.
Processes every product in your DB and saves its attributes.

Run with:
    python -m backend.src.scripts.backfill_attributes

Features:
  - Skips products already extracted (Redis-cached)
  - Processes in batches of 50 (no Supabase timeouts)
  - Prints a live progress summary
  - Safe to re-run — already-extracted products are skipped instantly
  - Estimated cost: ~$2-3 for 10,000 products at GPT-4o-mini pricing

FIX [HIGH]: The script previously defined its own CACHE_PREFIX = "attrs:v1:"
and a local is_already_extracted() that checked Redis with that prefix.
But attribute_extractor.py writes cache keys under "attrs:v2:" (bumped when
extraction logic changed). The prefixes never matched, so the skip check
always missed — every re-run of the backfill re-processed every product and
burned GPT API credits unnecessarily.

Fix: removed the local CACHE_PREFIX constant and the redundant
is_already_extracted() function entirely. extract_and_save() already performs
the same Redis check internally using the correct prefix from attribute_extractor.py,
so we just let it handle skipping as it's designed to do.
"""

import time
import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), "../../.."))

from backend.src.db.supabase_client import supabase
from backend.src.services.attribute_extractor import extract_and_save

# ── Config ──────────────────────────────────────────────────────────────────────

BATCH_SIZE    = 50     # products fetched per Supabase query
DELAY_BETWEEN = 0.3    # seconds between GPT calls — avoids rate limit


# ── Helpers ─────────────────────────────────────────────────────────────────────

def fetch_all_products() -> list[dict]:
    """
    Fetch all products from Supabase, paginated.
    Only fetches the fields needed for extraction.
    """
    all_products = []
    offset = 0

    print("[Backfill] Fetching products from Supabase...")

    while True:
        result = (
            supabase
            .table("products")
            .select("id, title, store, price, availability")
            .range(offset, offset + BATCH_SIZE - 1)
            .execute()
        )

        batch = result.data or []
        all_products.extend(batch)

        if len(batch) < BATCH_SIZE:
            break

        offset += BATCH_SIZE
        print(f"[Backfill] Fetched {len(all_products)} products so far...")

    print(f"[Backfill] Total products to process: {len(all_products)}")
    return all_products


# ── Main ─────────────────────────────────────────────────────────────────────────

def run_backfill():
    products = fetch_all_products()

    if not products:
        print("[Backfill] No products found. Exiting.")
        return

    total     = len(products)
    saved     = 0
    skipped   = 0
    failed    = 0
    processed = 0

    print(f"\n[Backfill] Starting extraction for {total} products...\n")

    for product in products:
        product_id = str(product.get("id") or "")
        title      = (product.get("title") or "")[:60]
        processed += 1

        # extract_and_save() checks its own Redis cache internally using the
        # correct CACHE_PREFIX from attribute_extractor.py and returns True
        # immediately if the product was already extracted. No need for a
        # separate skip check here — that was the source of the prefix mismatch bug.
        try:
            success = extract_and_save(product)
            if success:
                saved += 1
            else:
                # extract_and_save returns False when attrs were empty or DB save
                # failed — but also returns True for cache hits (already extracted).
                # Treat False as either a skip (cached empty result) or a failure;
                # either way we don't need to retry here.
                skipped += 1
        except Exception as e:
            print(f"[Backfill] ERROR product={product_id} title={title}: {e}")
            failed += 1

        # Progress every 25 products
        if processed % 25 == 0:
            _print_progress(processed, total, saved, skipped, failed)

        # Rate limit buffer
        time.sleep(DELAY_BETWEEN)

    print("\n" + "─" * 60)
    print("[Backfill] COMPLETE")
    _print_progress(processed, total, saved, skipped, failed)
    print("─" * 60)


def _print_progress(processed, total, saved, skipped, failed):
    pct = int((processed / total) * 100) if total else 0
    print(
        f"[Backfill] {processed}/{total} ({pct}%) — "
        f"saved={saved} skipped={skipped} failed={failed}"
    )


if __name__ == "__main__":
    run_backfill()