"""Item model, catalogue constants and queries."""

from __future__ import annotations

from datetime import date, timedelta

from models.database import get_db

CATEGORIES = [
    "Electronics",
    "Mobile Phones",
    "ID Cards",
    "Wallet & Purse",
    "Keys",
    "Bags & Backpacks",
    "Books & Stationery",
    "Clothing & Accessories",
    "Water Bottles",
    "Jewellery",
    "Spectacles",
    "Umbrella",
    "Sports Equipment",
    "Others",
]

COLORS = [
    "Black",
    "White",
    "Blue",
    "Red",
    "Green",
    "Yellow",
    "Grey",
    "Brown",
    "Pink",
    "Purple",
    "Orange",
    "Silver",
    "Gold",
    "Transparent",
    "Multicolour",
]

LOCATION_SUGGESTIONS = [
    "Main Block",
    "Central Library",
    "Canteen",
    "Main Auditorium",
    "Computer Science Block",
    "Mechanical Block",
    "Civil Block",
    "Electronics Block",
    "Parking Area",
    "Sports Ground",
    "Indoor Sports Complex",
    "Boys Hostel",
    "Girls Hostel",
    "College Bus Stand",
    "Open Air Theatre",
    "Administrative Office",
]

CATEGORY_ICONS = {
    "Electronics": "bi-cpu",
    "Mobile Phones": "bi-phone",
    "ID Cards": "bi-person-badge",
    "Wallet & Purse": "bi-wallet2",
    "Keys": "bi-key",
    "Bags & Backpacks": "bi-backpack",
    "Books & Stationery": "bi-book",
    "Clothing & Accessories": "bi-handbag",
    "Water Bottles": "bi-cup-straw",
    "Jewellery": "bi-gem",
    "Spectacles": "bi-eyeglasses",
    "Umbrella": "bi-umbrella",
    "Sports Equipment": "bi-trophy",
    "Others": "bi-box-seam",
}

STATUS_META = {
    "open": {"label": "Open", "badge": "badge-open", "icon": "bi-broadcast"},
    "pending_claim": {"label": "Claim pending", "badge": "badge-pending", "icon": "bi-hourglass-split"},
    "returned": {"label": "Returned", "badge": "badge-returned", "icon": "bi-patch-check"},
    "archived": {"label": "Archived", "badge": "badge-archived", "icon": "bi-archive"},
}

ITEM_TYPES = ("lost", "found")
ITEM_STATUSES = ("open", "pending_claim", "returned", "archived")
SORT_OPTIONS = {
    "newest": "i.created_at DESC, i.id DESC",
    "oldest": "i.created_at ASC, i.id ASC",
    "date_desc": "i.event_date DESC, i.id DESC",
    "date_asc": "i.event_date ASC, i.id ASC",
    "name_asc": "i.name COLLATE NOCASE ASC",
}

ITEM_SELECT = """
    SELECT i.*, u.full_name AS owner_name, u.email AS owner_email,
           u.student_id AS owner_student_id, u.department AS owner_department,
           u.phone AS owner_phone
    FROM items i
    JOIN users u ON u.id = i.user_id
"""


class Item:
    @staticmethod
    def create(
        user_id: int,
        item_type: str,
        name: str,
        category: str,
        description: str,
        color: str,
        location: str,
        event_date: str,
        identifying_details: str | None = None,
        image_filename: str | None = None,
        status: str = "open",
        created_at: str | None = None,
    ) -> int:
        db = get_db()
        if created_at:
            cursor = db.execute(
                """
                INSERT INTO items
                    (user_id, type, name, category, description, color, location, event_date,
                     identifying_details, image_filename, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id, item_type, name, category, description, color, location, event_date,
                    identifying_details, image_filename, status, created_at, created_at,
                ),
            )
        else:
            cursor = db.execute(
                """
                INSERT INTO items
                    (user_id, type, name, category, description, color, location, event_date,
                     identifying_details, image_filename, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id, item_type, name, category, description, color, location, event_date,
                    identifying_details, image_filename, status,
                ),
            )
        db.commit()
        return int(cursor.lastrowid)

    @staticmethod
    def get_by_id(item_id: int):
        return get_db().execute(f"{ITEM_SELECT} WHERE i.id = ?", (item_id,)).fetchone()

    @staticmethod
    def update(item_id: int, data: dict) -> None:
        allowed = {
            "name", "category", "description", "color", "location",
            "event_date", "identifying_details", "image_filename", "status",
        }
        fields = [f"{key} = ?" for key in data if key in allowed]
        values = [value for key, value in data.items() if key in allowed]
        if not fields:
            return
        fields.append("updated_at = datetime('now', 'localtime')")
        db = get_db()
        db.execute(f"UPDATE items SET {', '.join(fields)} WHERE id = ?", [*values, item_id])
        db.commit()

    @staticmethod
    def set_status(item_id: int, status: str) -> None:
        db = get_db()
        db.execute(
            "UPDATE items SET status = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
            (status, item_id),
        )
        db.commit()

    @staticmethod
    def delete(item_id: int) -> None:
        db = get_db()
        db.execute("DELETE FROM items WHERE id = ?", (item_id,))
        db.commit()

    @staticmethod
    def list_items(filters: dict | None = None, page: int | None = None, per_page: int = 9):
        filters = filters or {}
        where = ["1 = 1"]
        params: list = []

        q = (filters.get("q") or "").strip()
        if q:
            term = f"%{q}%"
            where.append(
                "(i.name LIKE ? OR i.description LIKE ? OR i.color LIKE ? OR i.location LIKE ? OR i.category LIKE ?)"
            )
            params.extend([term] * 5)

        if filters.get("category"):
            where.append("i.category = ?")
            params.append(filters["category"])
        if filters.get("location"):
            where.append("i.location = ?")
            params.append(filters["location"])
        if filters.get("type") in ITEM_TYPES:
            where.append("i.type = ?")
            params.append(filters["type"])
        if filters.get("status") in ITEM_STATUSES:
            where.append("i.status = ?")
            params.append(filters["status"])
        elif not filters.get("include_archived"):
            where.append("i.status != 'archived'")

        if filters.get("date_from"):
            where.append("i.event_date >= ?")
            params.append(filters["date_from"])
        if filters.get("date_to"):
            where.append("i.event_date <= ?")
            params.append(filters["date_to"])
        if filters.get("user_id"):
            where.append("i.user_id = ?")
            params.append(filters["user_id"])

        clause = " AND ".join(where)
        order = SORT_OPTIONS.get(filters.get("sort") or "newest", SORT_OPTIONS["newest"])
        db = get_db()
        total = int(
            db.execute(f"SELECT COUNT(*) AS total FROM items i WHERE {clause}", params).fetchone()["total"]
        )

        sql = f"{ITEM_SELECT} WHERE {clause} ORDER BY {order}"
        query_params = [*params]
        if page is not None:
            sql += " LIMIT ? OFFSET ?"
            query_params.extend([per_page, max(page - 1, 0) * per_page])
        rows = db.execute(sql, query_params).fetchall()
        return rows, total

    @staticmethod
    def recent_items(limit: int = 6, include_archived: bool = False):
        clause = "" if include_archived else "WHERE i.status != 'archived'"
        return get_db().execute(
            f"{ITEM_SELECT} {clause} ORDER BY i.created_at DESC, i.id DESC LIMIT ?", (limit,)
        ).fetchall()

    @staticmethod
    def candidates_for_matching(item, limit: int | None = None):
        """Open reports of the opposite type, excluding the same reporter's items."""
        opposite = "found" if item["type"] == "lost" else "lost"
        sql = f"""
            {ITEM_SELECT}
            WHERE i.type = ? AND i.status IN ('open', 'pending_claim') AND i.user_id != ?
            ORDER BY i.created_at DESC
        """
        params: list = [opposite, item["user_id"]]
        if limit:
            sql += " LIMIT ?"
            params.append(limit)
        return get_db().execute(sql, params).fetchall()

    @staticmethod
    def get_user_items(user_id: int, statuses: tuple[str, ...] | None = None, item_type: str | None = None):
        where = ["i.user_id = ?", "i.status != 'archived'"]
        params: list = [user_id]
        if statuses:
            placeholders = ", ".join("?" for _ in statuses)
            where.append(f"i.status IN ({placeholders})")
            params.extend(statuses)
        if item_type in ITEM_TYPES:
            where.append("i.type = ?")
            params.append(item_type)
        return get_db().execute(
            f"{ITEM_SELECT} WHERE {' AND '.join(where)} ORDER BY i.created_at DESC, i.id DESC", params
        ).fetchall()

    @staticmethod
    def location_options(limit: int = 60) -> list[str]:
        rows = get_db().execute(
            """
            SELECT location, COUNT(*) AS uses FROM items
            WHERE status != 'archived' AND trim(location) != ''
            GROUP BY location ORDER BY uses DESC, location COLLATE NOCASE ASC LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [row["location"] for row in rows]

    @staticmethod
    def stats() -> dict:
        db = get_db()
        rows = db.execute(
            "SELECT type, status, COUNT(*) AS total FROM items GROUP BY type, status"
        ).fetchall()
        stats = {
            "total": 0,
            "lost": 0,
            "found": 0,
            "returned": 0,
            "returned_found": 0,
            "returned_lost": 0,
            "archived": 0,
            "open": 0,
            "pending_claim": 0,
            "active": 0,
        }
        for row in rows:
            count = int(row["total"])
            item_type, status = row["type"], row["status"]
            stats["total"] += count
            stats[item_type] += count
            stats[status] = stats.get(status, 0) + count
            if status == "returned":
                stats[f"returned_{item_type}"] += count
            if status != "archived":
                stats["active"] += count
        return stats

    @staticmethod
    def category_counts() -> list[dict]:
        rows = get_db().execute(
            """
            SELECT category, COUNT(*) AS total FROM items
            WHERE status != 'archived'
            GROUP BY category ORDER BY total DESC, category ASC
            """
        ).fetchall()
        return [dict(row) for row in rows]

    @staticmethod
    def daily_counts(days: int = 14) -> list[dict]:
        """Return a complete, zero-filled daily series of lost/found report counts."""
        today = date.today()
        start = today - timedelta(days=days - 1)
        rows = get_db().execute(
            """
            SELECT date(created_at) AS day, type, COUNT(*) AS total
            FROM items
            WHERE date(created_at) >= ? AND date(created_at) <= ?
            GROUP BY date(created_at), type
            """,
            (start.isoformat(), today.isoformat()),
        ).fetchall()
        lookup = {(row["day"], row["type"]): int(row["total"]) for row in rows}
        series = []
        for offset in range(days):
            current = start + timedelta(days=offset)
            key = current.isoformat()
            series.append(
                {
                    "date": key,
                    "label": current.strftime("%d %b"),
                    "lost": lookup.get((key, "lost"), 0),
                    "found": lookup.get((key, "found"), 0),
                }
            )
        return series
