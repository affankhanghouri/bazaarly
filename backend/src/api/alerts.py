from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.src.api.auth import get_current_user, require_user_id
from backend.src.db.supabase_client import supabase
from backend.src.services.trust_service import add_trust_label

router = APIRouter(prefix="/alerts", tags=["alerts"])


class AlertCreate(BaseModel):
    user_id: str
    product_id: str
    target_price: int


@router.post("/")
def create_price_alert(
    data: AlertCreate,
    current_user: dict = Depends(get_current_user),
):
    require_user_id(data.user_id, current_user)

    product_result = (
        supabase
        .table("products")
        .select("*")
        .eq("id", data.product_id)
        .limit(1)
        .execute()
    )

    if not product_result.data:
        raise HTTPException(status_code=404, detail="Product not found")

    existing = (
        supabase
        .table("price_alerts")
        .select("*")
        .eq("user_id", data.user_id)
        .eq("product_id", data.product_id)
        .limit(1)
        .execute()
    )

    if existing.data:
        updated = (
            supabase
            .table("price_alerts")
            .update({
                "target_price": data.target_price,
                "is_active": True,
            })
            .eq("id", existing.data[0]["id"])
            .execute()
        )

        return {
            "message": "Price alert updated",
            "alert": updated.data[0] if updated.data else existing.data[0]
        }

    alert = {
        "user_id": data.user_id,
        "product_id": data.product_id,
        "target_price": data.target_price,
        "is_active": True,
    }

    result = (
        supabase
        .table("price_alerts")
        .insert(alert)
        .execute()
    )

    return {
        "message": "Price alert created",
        "alert": result.data[0] if result.data else alert
    }


@router.get("/user/{user_id}")
def get_user_alerts(
    user_id: str,
    current_user: dict = Depends(get_current_user),
):
    require_user_id(user_id, current_user)

    alerts_result = (
        supabase
        .table("price_alerts")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )

    alerts = alerts_result.data or []

    if not alerts:
        return {"user_id": user_id, "alerts": []}

    # --- FIX: batch fetch all products in ONE query ---
    product_ids = list({alert["product_id"] for alert in alerts})

    products_result = (
        supabase
        .table("products")
        .select("*")
        .in_("id", product_ids)
        .execute()
    )

    # Build a lookup dict: product_id -> product
    products_map = {}
    for product in (products_result.data or []):
        product = add_trust_label(product)
        products_map[str(product["id"])] = product
    # --------------------------------------------------

    final_alerts = []

    for alert in alerts:
        product = products_map.get(str(alert["product_id"]))

        final_alerts.append({
            "id": alert["id"],
            "user_id": alert["user_id"],
            "product_id": alert["product_id"],
            "target_price": alert["target_price"],
            "is_active": alert["is_active"],
            "created_at": alert["created_at"],
            "last_triggered_at": alert.get("last_triggered_at"),
            "product": product,
        })

    return {
        "user_id": user_id,
        "alerts": final_alerts
    }


@router.post("/check/user/{user_id}")
def check_user_price_alerts(
    user_id: str,
    current_user: dict = Depends(get_current_user),
):
    require_user_id(user_id, current_user)

    alerts_result = (
        supabase
        .table("price_alerts")
        .select("*")
        .eq("user_id", user_id)
        .eq("is_active", True)
        .execute()
    )

    alerts = alerts_result.data or []

    if not alerts:
        return {"user_id": user_id, "triggered_alerts": [], "count": 0}

    # --- FIX: batch fetch all products in ONE query ---
    product_ids = list({alert["product_id"] for alert in alerts})

    products_result = (
        supabase
        .table("products")
        .select("*")
        .in_("id", product_ids)
        .execute()
    )

    products_map = {
        str(p["id"]): p
        for p in (products_result.data or [])
    }
    # --------------------------------------------------

    triggered_alerts = []

    for alert in alerts:
        product = products_map.get(str(alert["product_id"]))

        if not product:
            continue

        current_price = int(product.get("price") or 0)
        target_price = int(alert["target_price"])

        if current_price > 0 and current_price <= target_price:
            supabase.table("price_alerts").update({
                "last_triggered_at": datetime.now(timezone.utc).isoformat()
            }).eq("id", alert["id"]).execute()

            triggered_alerts.append({
                "alert_id": alert["id"],
                "product_id": alert["product_id"],
                "title": product.get("title"),
                "store": product.get("store"),
                "current_price": current_price,
                "target_price": target_price,
                "message": "Price dropped to your target price."
            })

    return {
        "user_id": user_id,
        "triggered_alerts": triggered_alerts,
        "count": len(triggered_alerts)
    }


@router.delete("/{alert_id}")
def delete_price_alert(
    alert_id: str,
    current_user: dict = Depends(get_current_user),
):
    existing = (
        supabase
        .table("price_alerts")
        .select("*")
        .eq("id", alert_id)
        .limit(1)
        .execute()
    )

    if not existing.data:
        raise HTTPException(status_code=404, detail="Price alert not found")

    require_user_id(existing.data[0]["user_id"], current_user)

    supabase.table("price_alerts").delete().eq("id", alert_id).execute()

    return {
        "message": "Price alert deleted",
        "deleted_id": alert_id
    }