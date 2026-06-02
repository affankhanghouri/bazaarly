"""
alert_worker.py
---------------
Standalone background process — runs separately from the API server.

Start it with:
    python -m backend.src.workers.alert_worker

What it does every hour:
  1. Fetches ALL active price alerts from `price_alerts`
  2. Batch-fetches the matching products (ONE query, not N)
  3. For each alert: checks if current_price <= target_price
  4. If triggered:
       - Inserts a row into `alert_notifications`
       - Updates `last_triggered_at` on the alert
       - Deactivates the alert so the user isn't spammed
  5. Sleeps for 60 minutes, then repeats

Deduplication:
  - An alert is deactivated after it fires once.
  - User must re-enable it manually (or you can add a "re-arm" endpoint later).
  - This prevents the same alert writing 24 notifications per day.
"""

import time
import signal
import sys
from datetime import datetime, timezone

from backend.src.db.supabase_client import supabase

# ── Config ─────────────────────────────────────────────────────────────────────

CHECK_INTERVAL_SECONDS = 60 * 60   # 1 hour
BATCH_SIZE = 200                    # max alerts to fetch per run (Supabase page size)

# ── Graceful shutdown ───────────────────────────────────────────────────────────

_running = True


def _handle_signal(signum, frame):
    global _running
    print(f"\n[AlertWorker] Received signal {signum}. Shutting down gracefully...")
    _running = False


signal.signal(signal.SIGINT, _handle_signal)
signal.signal(signal.SIGTERM, _handle_signal)


# ── Core logic ──────────────────────────────────────────────────────────────────

def fetch_active_alerts() -> list[dict]:
    """
    Fetch all active alerts, paginated in batches of BATCH_SIZE.
    Returns the full list across all pages.
    """
    all_alerts = []
    offset = 0

    while True:
        result = (
            supabase
            .table("price_alerts")
            .select("id, user_id, product_id, target_price, last_triggered_at")
            .eq("is_active", True)
            .range(offset, offset + BATCH_SIZE - 1)
            .execute()
        )

        batch = result.data or []
        all_alerts.extend(batch)

        if len(batch) < BATCH_SIZE:
            break   # last page

        offset += BATCH_SIZE

    return all_alerts


def fetch_products_map(product_ids: list[str]) -> dict[str, dict]:
    """
    Batch-fetch all products in ONE query.
    Returns { product_id_str: product_dict }
    """
    if not product_ids:
        return {}

    result = (
        supabase
        .table("products")
        .select("id, title, price, store, image_url, product_url, availability")
        .in_("id", product_ids)
        .execute()
    )

    return {
        str(p["id"]): p
        for p in (result.data or [])
    }


def create_notification(alert: dict, product: dict, current_price: int) -> None:
    """
    Insert one row into alert_notifications.
    Table expected columns:
        user_id, alert_id, product_id, product_title, store,
        current_price, target_price, product_url, image_url,
        message, status, created_at
    """
    notification = {
        "user_id":       alert["user_id"],
        "alert_id":      alert["id"],
        "product_id":    alert["product_id"],
        "product_title": product.get("title", ""),
        "store":         product.get("store", ""),
        "current_price": current_price,
        "target_price":  int(alert["target_price"]),
        "product_url":   product.get("product_url", ""),
        "image_url":     product.get("image_url", ""),
        "message": (
            f"Price dropped to Rs.{current_price:,} — "
            f"your target was Rs.{int(alert['target_price']):,}."
        ),
        "status":     "unread",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    supabase.table("alert_notifications").insert(notification).execute()


def deactivate_alert(alert_id: str) -> None:
    """
    Mark alert as inactive + stamp last_triggered_at.
    User sees it as "triggered" in their alerts list.
    They can re-enable it from the frontend whenever they want.
    """
    supabase.table("price_alerts").update({
        "is_active":          False,
        "last_triggered_at":  datetime.now(timezone.utc).isoformat(),
    }).eq("id", alert_id).execute()


def run_check() -> dict:
    """
    One full sweep of all active alerts.
    Returns a summary dict for logging.
    """
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    print(f"\n[AlertWorker] ── Starting check at {now} ──")

    # Step 1 — fetch all active alerts
    alerts = fetch_active_alerts()
    print(f"[AlertWorker] Active alerts found: {len(alerts)}")

    if not alerts:
        return {"checked": 0, "triggered": 0, "errors": 0}

    # Step 2 — batch fetch all products in ONE query
    product_ids = list({str(a["product_id"]) for a in alerts})
    products_map = fetch_products_map(product_ids)
    print(f"[AlertWorker] Products fetched: {len(products_map)}")

    # Step 3 — evaluate each alert
    triggered = 0
    errors = 0

    for alert in alerts:
        try:
            product = products_map.get(str(alert["product_id"]))

            if not product:
                # Product was deleted or not found — skip silently
                continue

            availability = (product.get("availability") or "").lower()
            if "out" in availability:
                # Don't trigger on out-of-stock products
                continue

            current_price = int(product.get("price") or 0)
            target_price  = int(alert["target_price"])

            if current_price <= 0:
                continue

            if current_price <= target_price:
                # ── Price hit! ───────────────────────────────────────────
                print(
                    f"[AlertWorker] TRIGGERED alert={alert['id']} "
                    f"user={alert['user_id']} "
                    f"product={product.get('title', '')[:40]} "
                    f"price=Rs.{current_price:,} target=Rs.{target_price:,}"
                )

                create_notification(alert, product, current_price)
                deactivate_alert(alert["id"])
                triggered += 1

        except Exception as e:
            print(f"[AlertWorker] ERROR on alert={alert.get('id')}: {e}")
            errors += 1

    summary = {
        "checked":   len(alerts),
        "triggered": triggered,
        "errors":    errors,
    }

    print(
        f"[AlertWorker] Done — "
        f"checked={summary['checked']} "
        f"triggered={summary['triggered']} "
        f"errors={summary['errors']}"
    )

    return summary


# ── Entry point ─────────────────────────────────────────────────────────────────

def main():
    print("[AlertWorker] Starting up...")
    print(f"[AlertWorker] Will check every {CHECK_INTERVAL_SECONDS // 60} minutes")

    while _running:
        try:
            run_check()
        except Exception as e:
            # Top-level safety net — worker must never crash
            print(f"[AlertWorker] FATAL ERROR in run_check: {e}")

        if not _running:
            break

        print(f"[AlertWorker] Sleeping {CHECK_INTERVAL_SECONDS // 60} min...")

        # Sleep in 1-second ticks so SIGINT is caught quickly
        for _ in range(CHECK_INTERVAL_SECONDS):
            if not _running:
                break
            time.sleep(1)

    print("[AlertWorker] Stopped.")
    sys.exit(0)


if __name__ == "__main__":
    main()