from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional

from backend.src.api.auth import get_current_user, require_user_id
from backend.src.db.supabase_client import supabase
from backend.src.services.trust_service import add_trust_label

router = APIRouter(prefix="/watchlist", tags=["watchlist"])


class WatchlistCreate(BaseModel):
    user_id: str
    product_id: str
    target_price: Optional[int] = None


@router.post("/")
def add_to_watchlist(
    data: WatchlistCreate,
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
        .table("watchlist")
        .select("*")
        .eq("user_id", data.user_id)
        .eq("product_id", data.product_id)
        .limit(1)
        .execute()
    )

    if existing.data:
        return {
            "message": "Product already in watchlist",
            "watchlist_item": existing.data[0]
        }

    item = {
        "user_id": data.user_id,
        "product_id": data.product_id,
        "target_price": data.target_price,
    }

    result = (
        supabase
        .table("watchlist")
        .insert(item)
        .execute()
    )

    return {
        "message": "Product added to watchlist",
        "watchlist_item": result.data[0] if result.data else item
    }


@router.get("/{user_id}")
def get_watchlist(
    user_id: str,
    current_user: dict = Depends(get_current_user),
):
    require_user_id(user_id, current_user)

    watchlist_result = (
        supabase
        .table("watchlist")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )

    items = watchlist_result.data or []

    if not items:
        return {"user_id": user_id, "watchlist": []}

    # --- FIX: batch fetch all products in ONE query ---
    product_ids = list({item["product_id"] for item in items})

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

    final_items = []

    for item in items:
        product = products_map.get(str(item["product_id"]))

        final_items.append({
            "id": item["id"],
            "user_id": item["user_id"],
            "product_id": item["product_id"],
            "target_price": item.get("target_price"),
            "created_at": item.get("created_at"),
            "product": product
        })

    return {
        "user_id": user_id,
        "watchlist": final_items
    }


@router.delete("/{watchlist_id}")
def remove_from_watchlist(
    watchlist_id: str,
    current_user: dict = Depends(get_current_user),
):
    existing = (
        supabase
        .table("watchlist")
        .select("*")
        .eq("id", watchlist_id)
        .limit(1)
        .execute()
    )

    if not existing.data:
        raise HTTPException(status_code=404, detail="Watchlist item not found")

    require_user_id(existing.data[0]["user_id"], current_user)

    supabase.table("watchlist").delete().eq("id", watchlist_id).execute()

    return {
        "message": "Product removed from watchlist",
        "deleted_id": watchlist_id
    }