from fastapi import APIRouter, Depends, HTTPException

from backend.src.api.auth import get_current_user, require_user_id
from backend.src.db.supabase_client import supabase

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("/{user_id}")
def get_user_notifications(
    user_id: str,
    current_user: dict = Depends(get_current_user),
):
    require_user_id(user_id, current_user)

    result = (
        supabase
        .table("alert_notifications")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )

    return {
        "user_id": user_id,
        "notifications": result.data or []
    }


@router.post("/{notification_id}/read")
def mark_notification_as_read(
    notification_id: str,
    current_user: dict = Depends(get_current_user),
):
    existing = (
        supabase
        .table("alert_notifications")
        .select("*")
        .eq("id", notification_id)
        .limit(1)
        .execute()
    )

    if not existing.data:
        raise HTTPException(status_code=404, detail="Notification not found")

    require_user_id(existing.data[0]["user_id"], current_user)

    result = (
        supabase
        .table("alert_notifications")
        .update({"status": "read"})
        .eq("id", notification_id)
        .execute()
    )

    return {
        "message": "Notification marked as read",
        "notification": result.data[0] if result.data else None
    }


@router.delete("/{notification_id}")
def delete_notification(
    notification_id: str,
    current_user: dict = Depends(get_current_user),
):
    existing = (
        supabase
        .table("alert_notifications")
        .select("*")
        .eq("id", notification_id)
        .limit(1)
        .execute()
    )

    if not existing.data:
        raise HTTPException(status_code=404, detail="Notification not found")

    require_user_id(existing.data[0]["user_id"], current_user)

    supabase.table("alert_notifications").delete().eq("id", notification_id).execute()

    return {
        "message": "Notification deleted",
        "deleted_id": notification_id
    }
