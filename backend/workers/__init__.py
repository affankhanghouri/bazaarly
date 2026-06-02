"""
alert_worker.py

Runs as a background process — checks ALL active price alerts
across ALL users every hour and sends notifications when prices drop.

Run it with:
    python -m backend.src.workers.alert_worker

Or add it to your scheduler in run_scrapers.py
"""

import time
import schedule
from datetime import datetime, timezone

from backend.src.db.supabase_client import supabase


def check_all_alerts():
    """
    Check every active price alert in the system.
    When a product's current price <= target price:
    - Mark alert as triggered
    - Create a notification in alert_notifications table
    """
    print(f"\n[AlertWorker] Running at {datetime.now().strftime('%Y-%m-%d %H:%M')}")

    try:
        # Fetch all active alerts across all users
        alerts_result = (
            supabase
            .table("price_alerts")
            .select("*")
            .eq("is_active", True)
            .execute()
        )

        alerts = alerts_result.data or []

        if not alerts:
            print("[AlertWorker] No active alerts found.")
            return

        print(f"[AlertWorker] Checking {len(alerts)} active alerts...")

        # Batch fetch all relevant products in one query
        product_ids = list({alert["product_id"] for alert in alerts})

        products_result = (
            supabase
            .table("products")
            .select("id, title, price, store, image_url, product_url, availability")
            .in_("id", product_ids)
            .execute()
        )

        products_map = {
            str(p["id"]): p
            for p in (products_result.data or [])
        }

        triggered = 0
        notifications = []
        alert_updates = []

        for alert in alerts:
            product = products_map.get(str(alert["product_id"]))

            if not product:
                continue

            current_price = int(product.get("price") or 0)
            target_price = int(alert["target_price"])

            if current_price <= 0:
                continue

            if current_price <= target_price:
                now = datetime.now(timezone.utc).isoformat()

                # Queue alert update
                alert_updates.append({
                    "id": alert["id"],
                    "last_triggered_at": now,
                })

                # Queue notification
                notifications.append({
                    "user_id": alert["user_id"],
                    "alert_id": alert["id"],
                    "product_id": alert["product_id"],
                    "message": f"Price dropped! {product.get('title', 'Your product')} is now Rs.{current_price:,} on {product.get('store')} — your target was Rs.{target_price:,}.",
                    "current_price": current_price,
                    "target_price": target_price,
                    "store": product.get("store"),
                    "product_title": product.get("title"),
                    "product_url": product.get("product_url"),
                    "image_url": product.get("image_url"),
                    "status": "unread",
                    "created_at": now,
                })

                triggered += 1

        # Save all alert updates
        for update in alert_updates:
            try:
                supabase.table("price_alerts").update({
                    "last_triggered_at": update["last_triggered_at"]
                }).eq("id", update["id"]).execute()
            except Exception as e:
                print(f"[AlertWorker] Failed to update alert {update['id']}: {e}")

        # Save all notifications in one batch
        if notifications:
            try:
                supabase.table("alert_notifications").insert(notifications).execute()
                print(f"[AlertWorker] Created {len(notifications)} notifications")
            except Exception as e:
                print(f"[AlertWorker] Failed to save notifications: {e}")

        print(f"[AlertWorker] Done — {triggered} alerts triggered out of {len(alerts)} checked")

    except Exception as e:
        print(f"[AlertWorker] Fatal error: {e}")


def run_scheduler():
    """Run alert checker every hour."""
    print("[AlertWorker] Starting. Will check alerts every hour.")
    print("[AlertWorker] Running first check now...")

    # Run immediately on start
    check_all_alerts()

    # Then every hour
    schedule.every(1).hours.do(check_all_alerts)

    while True:
        schedule.run_pending()
        time.sleep(60)


if __name__ == "__main__":
    run_scheduler()