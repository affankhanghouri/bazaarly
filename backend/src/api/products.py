from fastapi import APIRouter, HTTPException
from backend.src.db.supabase_client import supabase
from backend.src.services.trust_service import add_trust_label

router = APIRouter(prefix="/products", tags=["products"])


@router.get("/{product_id}")
def get_product(product_id: str):
    result = (
        supabase
        .table("products")
        .select("*")
        .eq("id", product_id)
        .limit(1)
        .execute()
    )

    if not result.data:
        raise HTTPException(status_code=404, detail="Product not found")

    product = result.data[0]
    product = add_trust_label(product)

    return {"product": product}


@router.get("/{product_id}/history")
def get_product_price_history(product_id: str):
    result = (
        supabase
        .table("price_history")
        .select("*")
        .eq("product_id", product_id)
        .order("created_at", desc=False)
        .execute()
    )

    return {
        "product_id": product_id,
        "history": result.data or []
    }


@router.post("/{product_id}/history/snapshot")
def create_price_snapshot(product_id: str):
    product_result = (
        supabase
        .table("products")
        .select("*")
        .eq("id", product_id)
        .limit(1)
        .execute()
    )

    if not product_result.data:
        raise HTTPException(status_code=404, detail="Product not found")

    product = product_result.data[0]

    snapshot = {
        "product_id": str(product["id"]),
        "price": product["price"],
        "store": product.get("store"),
        "availability": product.get("availability", "In Stock"),
    }

    insert_result = (
        supabase
        .table("price_history")
        .insert(snapshot)
        .execute()
    )

    return {
        "message": "Price snapshot created",
        "snapshot": insert_result.data[0] if insert_result.data else snapshot
    }