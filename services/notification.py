"""In-app notification helpers."""

from __future__ import annotations

from models.database import get_db
from models.user import User

VALID_TYPES = {"match", "claim", "status", "system"}


def _safe_link(link: str | None) -> str | None:
    if not link:
        return None
    link = str(link).strip()
    if not link.startswith("/") or link.startswith("//"):
        return None
    return link[:300]


def create_notification(
    user_id: int,
    title: str,
    message: str,
    notification_type: str = "system",
    link: str | None = None,
    commit: bool = True,
) -> int | None:
    if notification_type not in VALID_TYPES:
        notification_type = "system"
    db = get_db()
    cursor = db.execute(
        """
        INSERT INTO notifications (user_id, title, message, type, link)
        VALUES (?, ?, ?, ?, ?)
        """,
        (int(user_id), title[:160], message[:600], notification_type, _safe_link(link)),
    )
    if commit:
        db.commit()
    return int(cursor.lastrowid)


def notify_admins(title: str, message: str, notification_type: str = "system", link: str | None = None, commit: bool = True) -> None:
    for admin_id in User.active_admin_ids():
        create_notification(admin_id, title, message, notification_type, link, commit=commit)


def unread_count(user_id: int) -> int:
    row = get_db().execute(
        "SELECT COUNT(*) AS total FROM notifications WHERE user_id = ? AND is_read = 0", (user_id,)
    ).fetchone()
    return int(row["total"])


def recent_for_user(user_id: int, limit: int = 6):
    return get_db().execute(
        "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
        (user_id, limit),
    ).fetchall()


def list_for_user(user_id: int, limit: int = 100):
    return get_db().execute(
        "SELECT * FROM notifications WHERE user_id = ? ORDER BY is_read ASC, created_at DESC, id DESC LIMIT ?",
        (user_id, limit),
    ).fetchall()


def get_for_user(notification_id: int, user_id: int):
    return get_db().execute(
        "SELECT * FROM notifications WHERE id = ? AND user_id = ?", (notification_id, user_id)
    ).fetchone()


def mark_read(notification_id: int, user_id: int) -> bool:
    db = get_db()
    cursor = db.execute(
        "UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?", (notification_id, user_id)
    )
    db.commit()
    return cursor.rowcount > 0


def mark_all_read(user_id: int) -> int:
    db = get_db()
    cursor = db.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ? AND is_read = 0", (user_id,))
    db.commit()
    return cursor.rowcount
