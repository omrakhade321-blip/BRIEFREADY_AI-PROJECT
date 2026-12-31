"""User notifications & platform announcements endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from ..db import db_session
from ..deps import require_user

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


@router.get("")
def list_notifications(user=Depends(require_user)):
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT id, category, title, message, is_read, created_at
            FROM notifications
            WHERE user_id = ?
            ORDER BY id DESC LIMIT 40;
            """,
            (user["id"],),
        ).fetchall()
        unread = sum(1 for r in rows if not r["is_read"])
        anns = conn.execute(
            "SELECT id, title, message, level, created_at FROM announcements WHERE is_active = 1 ORDER BY id DESC LIMIT 5;"
        ).fetchall()
    return {
        "unread_count": unread,
        "notifications": [dict(r) for r in rows],
        "announcements": [dict(a) for a in anns],
    }


@router.post("/{notif_id}/read")
def mark_notification_read(notif_id: int, user=Depends(require_user)):
    with db_session() as conn:
        conn.execute(
            "UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?;",
            (notif_id, user["id"]),
        )
    return {"message": "Marked as read."}


@router.post("/read-all")
def mark_all_read(user=Depends(require_user)):
    with db_session() as conn:
        conn.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?;", (user["id"],))
    return {"message": "All notifications marked as read."}
