from datetime import datetime, timezone, timedelta

from backend.src.db.supabase_client import supabase


def should_trigger_alert(current_price: int, target_price: int) -> bool:
    return current_price > 0 and current_price <= target_price


def has_pending_notification(alert_id: str) -> bool:
    result = (
        supabase
        .table("alert_notifications")
        .select("id")
        .eq("alert_id", alert_id)
        .eq("status", "pending")
        .limit(1)
        .execute()
    )
    return bool(result.data)


def is_on_cooldown(last_triggered_at: str | None, hours: int = 24) -> bool:
    """Ensures we don't spam the user with the same alert continuously."""
    if not last_triggered_at:
        return False
    try:
        last_triggered = datetime.fromisoformat(last_triggered_at.replace("Z", "+00:00"))
        return datetime.now(timezone.utc) < last_triggered + timedelta(hours=hours)
    except ValueError:
        return False


def check_price_alerts():
    alerts_result = (
        supabase
        .table("price_alerts")
        .select("*")
        .eq("is_active", True)
        .execute()
    )

    alerts = alerts_result.data or []

    print(f"Checking {len(alerts)} active price alerts...")

    triggered_count = 0

    for alert in alerts:
        # Enforce 24 hour cooldown to prevent spam
        if is_on_cooldown(alert.get("last_triggered_at")):
            continue

        product_id = alert["product_id"]

        product_result = (
            supabase
            .table("products")
            .select("*")
            .eq("id", product_id)
            .limit(1)
            .execute()
        )

        if not product_result.data:
            continue

        product = product_result.data[0]

        current_price = int(product.get("price") or 0)
        target_price = int(alert.get("target_price") or 0)

        if not should_trigger_alert(current_price, target_price):
            continue

        if has_pending_notification(alert["id"]):
            print(f"Pending notification already exists for alert {alert['id']}")
            continue

        notification = {
            "user_id": alert["user_id"],
            "alert_id": alert["id"],
            "product_id": product_id,
            "title": product.get("title"),
            "current_price": current_price,
            "target_price": target_price,
            "message": f"Price dropped to Rs. {current_price}. Your target was Rs. {target_price}.",
            "status": "pending",
        }

        supabase.table("alert_notifications").insert(notification).execute()

        supabase.table("price_alerts").update({
            "last_triggered_at": datetime.now(timezone.utc).isoformat()
        }).eq("id", alert["id"]).execute()

        triggered_count += 1

        print(f"Triggered alert for: {product.get('title')}")

    print(f"Done. Triggered {triggered_count} alerts.")


if __name__ == "__main__":
    check_price_alerts()