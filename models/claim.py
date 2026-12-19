"""Ownership claim model and review workflow."""

from __future__ import annotations

from models.database import get_db

CLAIM_SELECT = """
    SELECT c.*,
           i.name AS item_name, i.type AS item_type, i.status AS item_status,
           i.image_filename AS item_image, i.category AS item_category, i.color AS item_color,
           i.location AS item_location, i.event_date AS item_event_date,
           i.description AS item_description, i.user_id AS item_owner_id,
           finder.full_name AS finder_name, finder.email AS finder_email,
           u.full_name AS claimant_name, u.email AS claimant_email,
           u.student_id AS claimant_student_id, u.department AS claimant_department,
           u.phone AS claimant_phone,
           li.name AS lost_item_name, li.status AS lost_item_status,
           li.event_date AS lost_item_date, li.location AS lost_item_location,
           li.description AS lost_item_description,
           r.full_name AS reviewer_name
    FROM claims c
    JOIN items i ON i.id = c.item_id
    JOIN users u ON u.id = c.claimant_id
    JOIN users finder ON finder.id = i.user_id
    LEFT JOIN items li ON li.id = c.lost_item_id
    LEFT JOIN users r ON r.id = c.reviewed_by
"""


class Claim:
    @staticmethod
    def create(
        item_id: int,
        claimant_id: int,
        message: str,
        supporting_info: str | None = None,
        lost_item_id: int | None = None,
        status: str = "pending",
        created_at: str | None = None,
    ) -> int:
        db = get_db()
        if created_at:
            cursor = db.execute(
                """
                INSERT INTO claims (item_id, claimant_id, lost_item_id, message, supporting_info, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (item_id, claimant_id, lost_item_id, message, supporting_info, status, created_at),
            )
        else:
            cursor = db.execute(
                """
                INSERT INTO claims (item_id, claimant_id, lost_item_id, message, supporting_info, status)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (item_id, claimant_id, lost_item_id, message, supporting_info, status),
            )
        db.commit()
        return int(cursor.lastrowid)

    @staticmethod
    def get_by_id(claim_id: int):
        return get_db().execute(f"{CLAIM_SELECT} WHERE c.id = ?", (claim_id,)).fetchone()

    @staticmethod
    def pending_for(item_id: int, claimant_id: int):
        return get_db().execute(
            "SELECT * FROM claims WHERE item_id = ? AND claimant_id = ? AND status = 'pending'",
            (item_id, claimant_id),
        ).fetchone()

    @staticmethod
    def list_for_user(claimant_id: int):
        return get_db().execute(
            f"{CLAIM_SELECT} WHERE c.claimant_id = ? ORDER BY c.created_at DESC, c.id DESC",
            (claimant_id,),
        ).fetchall()

    @staticmethod
    def list_all(status: str = "", search: str = "", page: int = 1, per_page: int = 12):
        where = ["1 = 1"]
        params: list = []
        if status in {"pending", "approved", "rejected"}:
            where.append("c.status = ?")
            params.append(status)
        if search:
            term = f"%{search.strip()}%"
            where.append(
                "(i.name LIKE ? OR u.full_name LIKE ? OR u.email LIKE ? OR COALESCE(u.student_id, '') LIKE ? OR CAST(c.id AS TEXT) = ?)"
            )
            params.extend([term, term, term, term, search.strip()])
        clause = " AND ".join(where)
        db = get_db()
        total = int(
            db.execute(
                f"""
                SELECT COUNT(*) AS total FROM claims c
                JOIN items i ON i.id = c.item_id
                JOIN users u ON u.id = c.claimant_id
                WHERE {clause}
                """,
                params,
            ).fetchone()["total"]
        )
        rows = db.execute(
            f"""
            {CLAIM_SELECT}
            WHERE {clause}
            ORDER BY CASE c.status WHEN 'pending' THEN 0 WHEN 'approved' THEN 1 ELSE 2 END,
                     c.created_at DESC, c.id DESC
            LIMIT ? OFFSET ?
            """,
            [*params, per_page, max(page - 1, 0) * per_page],
        ).fetchall()
        return rows, total

    @staticmethod
    def stats() -> dict:
        row = get_db().execute(
            """
            SELECT COUNT(*) AS total,
                   COALESCE(SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END), 0) AS pending,
                   COALESCE(SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END), 0) AS approved,
                   COALESCE(SUM(CASE WHEN status = 'rejected' THEN 1 ELSE 0 END), 0) AS rejected
            FROM claims
            """
        ).fetchone()
        return dict(row)

    @staticmethod
    def review(claim_id: int, decision: str, admin_note: str, reviewer_id: int):
        """Approve or reject a pending claim atomically.

        Approval marks the found item (and the claimant's linked lost report, when present)
        as returned, rejects competing pending claims and notifies everyone affected.
        Returns (claim, changed, reason).
        """
        if decision not in {"approved", "rejected"}:
            raise ValueError("Invalid review decision")

        # Imported here to keep the data layer free of circular imports at module load.
        from services.activity import log_activity
        from services.notification import create_notification

        db = get_db()
        claim = Claim.get_by_id(claim_id)
        if claim is None:
            return None, False, "not_found"
        if claim["status"] != "pending":
            return claim, False, "already_reviewed"
        if decision == "approved" and claim["item_status"] not in {"open", "pending_claim"}:
            return claim, False, "item_unavailable"

        note = (admin_note or "").strip()[:1000]
        try:
            if decision == "approved":
                db.execute(
                    """
                    UPDATE claims SET status = 'approved', admin_note = ?, reviewed_by = ?,
                                      reviewed_at = datetime('now', 'localtime')
                    WHERE id = ? AND status = 'pending'
                    """,
                    (note or "Ownership verified by the campus administrator.", reviewer_id, claim_id),
                )
                db.execute(
                    "UPDATE items SET status = 'returned', updated_at = datetime('now', 'localtime') WHERE id = ?",
                    (claim["item_id"],),
                )
                if claim["lost_item_id"]:
                    db.execute(
                        """
                        UPDATE items SET status = 'returned', updated_at = datetime('now', 'localtime')
                        WHERE id = ? AND user_id = ? AND type = 'lost' AND status != 'archived'
                        """,
                        (claim["lost_item_id"], claim["claimant_id"]),
                    )

                competing = db.execute(
                    """
                    SELECT id, claimant_id FROM claims
                    WHERE item_id = ? AND id != ? AND status = 'pending'
                    """,
                    (claim["item_id"], claim_id),
                ).fetchall()
                if competing:
                    db.execute(
                        """
                        UPDATE claims SET status = 'rejected', admin_note = ?, reviewed_by = ?,
                                          reviewed_at = datetime('now', 'localtime')
                        WHERE item_id = ? AND id != ? AND status = 'pending'
                        """,
                        (
                            "Another ownership claim was approved for this item.",
                            reviewer_id,
                            claim["item_id"],
                            claim_id,
                        ),
                    )

                create_notification(
                    claim["claimant_id"],
                    "Ownership claim approved",
                    f"Your claim for “{claim['item_name']}” has been approved. Please collect the item from the campus lost & found desk.",
                    "claim",
                    f"/claims/{claim_id}",
                    commit=False,
                )
                if claim["item_owner_id"] != claim["claimant_id"]:
                    create_notification(
                        claim["item_owner_id"],
                        "Reported item marked as returned",
                        f"“{claim['item_name']}”, which you reported, has been returned to its owner. Thank you for helping.",
                        "status",
                        f"/items/{claim['item_id']}",
                        commit=False,
                    )
                for other in competing:
                    create_notification(
                        other["claimant_id"],
                        "Ownership claim could not be approved",
                        f"The item “{claim['item_name']}” was returned to another verified claimant, so your pending claim was closed.",
                        "claim",
                        f"/claims/{other['id']}",
                        commit=False,
                    )
                log_activity(
                    reviewer_id,
                    "Approved ownership claim",
                    "claim",
                    claim_id,
                    f"{claim['item_name']} returned to {claim['claimant_name']}",
                    commit=False,
                )
            else:
                db.execute(
                    """
                    UPDATE claims SET status = 'rejected', admin_note = ?, reviewed_by = ?,
                                      reviewed_at = datetime('now', 'localtime')
                    WHERE id = ? AND status = 'pending'
                    """,
                    (note or "The submitted details could not be verified.", reviewer_id, claim_id),
                )
                create_notification(
                    claim["claimant_id"],
                    "Ownership claim needs attention",
                    f"Your claim for “{claim['item_name']}” was not approved. Open the claim to read the reviewer's note.",
                    "claim",
                    f"/claims/{claim_id}",
                    commit=False,
                )
                remaining = db.execute(
                    "SELECT COUNT(*) AS total FROM claims WHERE item_id = ? AND status = 'pending'",
                    (claim["item_id"],),
                ).fetchone()["total"]
                if claim["item_status"] == "pending_claim" and int(remaining) == 0:
                    db.execute(
                        "UPDATE items SET status = 'open', updated_at = datetime('now', 'localtime') WHERE id = ?",
                        (claim["item_id"],),
                    )
                    create_notification(
                        claim["item_owner_id"],
                        "Your found item is open again",
                        f"The pending claim on “{claim['item_name']}” was not approved, so your report is active again.",
                        "status",
                        f"/items/{claim['item_id']}",
                        commit=False,
                    )
                log_activity(
                    reviewer_id,
                    "Rejected ownership claim",
                    "claim",
                    claim_id,
                    f"Claim for {claim['item_name']} by {claim['claimant_name']}",
                    commit=False,
                )
            db.commit()
        except Exception:
            db.rollback()
            raise
        return Claim.get_by_id(claim_id), True, "ok"
