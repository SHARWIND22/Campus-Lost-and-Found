"""User model and queries."""

from __future__ import annotations

from models.database import get_db


class User:
    @staticmethod
    def create(
        full_name: str,
        email: str,
        password_hash: str,
        student_id: str | None = None,
        department: str | None = None,
        phone: str | None = None,
        role: str = "student",
        is_active: int = 1,
    ) -> int:
        db = get_db()
        cursor = db.execute(
            """
            INSERT INTO users (full_name, email, student_id, department, phone, password_hash, role, is_active)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (full_name, email.lower(), student_id, department, phone, password_hash, role, is_active),
        )
        db.commit()
        return int(cursor.lastrowid)

    @staticmethod
    def get_by_id(user_id: int):
        return get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

    @staticmethod
    def get_by_email(email: str):
        return get_db().execute(
            "SELECT * FROM users WHERE email = ? COLLATE NOCASE", (email.strip().lower(),)
        ).fetchone()

    @staticmethod
    def email_exists(email: str) -> bool:
        row = get_db().execute(
            "SELECT 1 FROM users WHERE email = ? COLLATE NOCASE", (email.strip().lower(),)
        ).fetchone()
        return row is not None

    @staticmethod
    def student_id_exists(student_id: str) -> bool:
        if not student_id:
            return False
        row = get_db().execute(
            "SELECT 1 FROM users WHERE student_id = ? COLLATE NOCASE", (student_id.strip(),)
        ).fetchone()
        return row is not None

    @staticmethod
    def list_users(search: str = "", role: str = "", status: str = "", page: int = 1, per_page: int = 12):
        where = ["1 = 1"]
        params: list = []
        if search:
            term = f"%{search.strip()}%"
            where.append(
                "(full_name LIKE ? OR email LIKE ? OR COALESCE(student_id, '') LIKE ? OR COALESCE(department, '') LIKE ?)"
            )
            params.extend([term, term, term, term])
        if role in {"student", "admin"}:
            where.append("role = ?")
            params.append(role)
        if status == "active":
            where.append("is_active = 1")
        elif status == "inactive":
            where.append("is_active = 0")

        clause = " AND ".join(where)
        db = get_db()
        total = db.execute(f"SELECT COUNT(*) AS total FROM users WHERE {clause}", params).fetchone()["total"]
        offset = max(page - 1, 0) * per_page
        rows = db.execute(
            f"""
            SELECT * FROM users
            WHERE {clause}
            ORDER BY CASE role WHEN 'admin' THEN 0 ELSE 1 END, created_at DESC, id DESC
            LIMIT ? OFFSET ?
            """,
            [*params, per_page, offset],
        ).fetchall()
        return rows, int(total)

    @staticmethod
    def set_active(user_id: int, is_active: bool) -> None:
        db = get_db()
        db.execute("UPDATE users SET is_active = ? WHERE id = ?", (1 if is_active else 0, user_id))
        db.commit()

    @staticmethod
    def set_role(user_id: int, role: str) -> None:
        if role not in {"student", "admin"}:
            raise ValueError("Invalid role")
        db = get_db()
        db.execute("UPDATE users SET role = ? WHERE id = ?", (role, user_id))
        db.commit()

    @staticmethod
    def count_students(active_only: bool = False) -> int:
        sql = "SELECT COUNT(*) AS total FROM users WHERE role = 'student'"
        if active_only:
            sql += " AND is_active = 1"
        return int(get_db().execute(sql).fetchone()["total"])

    @staticmethod
    def count_admins(active_only: bool = True) -> int:
        sql = "SELECT COUNT(*) AS total FROM users WHERE role = 'admin' AND is_active = 1"
        if not active_only:
            sql = "SELECT COUNT(*) AS total FROM users WHERE role = 'admin'"
        return int(get_db().execute(sql).fetchone()["total"])

    @staticmethod
    def active_admin_ids() -> list[int]:
        rows = get_db().execute("SELECT id FROM users WHERE role = 'admin' AND is_active = 1").fetchall()
        return [int(row["id"]) for row in rows]

    @staticmethod
    def counts() -> dict:
        row = get_db().execute(
            """
            SELECT
                COUNT(*) AS total,
                COALESCE(SUM(CASE WHEN role = 'student' THEN 1 ELSE 0 END), 0) AS students,
                COALESCE(SUM(CASE WHEN role = 'student' AND is_active = 1 THEN 1 ELSE 0 END), 0) AS active_students,
                COALESCE(SUM(CASE WHEN is_active = 0 THEN 1 ELSE 0 END), 0) AS inactive
            FROM users
            """
        ).fetchone()
        return dict(row)
