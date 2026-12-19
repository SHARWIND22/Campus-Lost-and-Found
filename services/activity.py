"""Audit-style activity feed used by the administrator dashboard."""

from __future__ import annotations

from models.database import get_db


def log_activity(
    user_id: int | None,
    action: str,
    entity_type: str | None = None,
    entity_id: int | None = None,
    details: str | None = None,
    commit: bool = True,
) -> int:
    db = get_db()
    cursor = db.execute(
        """
        INSERT INTO activity_logs (user_id, action, entity_type, entity_id, details)
        VALUES (?, ?, ?, ?, ?)
        """,
        (user_id, action[:160], entity_type, entity_id, (details or "")[:400] or None),
    )
    if commit:
        db.commit()
    return int(cursor.lastrowid)


def recent_activities(limit: int = 8):
    return get_db().execute(
        """
        SELECT a.*, u.full_name AS actor_name, u.role AS actor_role
        FROM activity_logs a
        LEFT JOIN users u ON u.id = a.user_id
        ORDER BY a.created_at DESC, a.id DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()


def list_activities(page: int = 1, per_page: int = 15):
    db = get_db()
    total = int(db.execute("SELECT COUNT(*) AS total FROM activity_logs").fetchone()["total"])
    rows = db.execute(
        """
        SELECT a.*, u.full_name AS actor_name, u.role AS actor_role
        FROM activity_logs a
        LEFT JOIN users u ON u.id = a.user_id
        ORDER BY a.created_at DESC, a.id DESC
        LIMIT ? OFFSET ?
        """,
        (per_page, max(page - 1, 0) * per_page),
    ).fetchall()
    return rows, total
