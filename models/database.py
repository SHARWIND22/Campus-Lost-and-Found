"""SQLite connection management and schema initialisation."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from flask import current_app, g
from werkzeug.security import generate_password_hash

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def get_db() -> sqlite3.Connection:
    """Return a request-scoped SQLite connection with foreign keys enabled."""
    if "db" not in g:
        database_path = Path(current_app.config["DATABASE"])
        database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(database_path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 15000")
        g.db = connection
    return g.db


def close_db(_error: BaseException | None = None) -> None:
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db() -> None:
    """Create tables if required and seed the configured administrator."""
    connection = get_db()
    connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    connection.commit()

    admin_email = (current_app.config.get("ADMIN_EMAIL") or "").strip().lower()
    admin_password = current_app.config.get("ADMIN_PASSWORD") or ""
    if not admin_email or not admin_password:
        current_app.logger.warning("ADMIN_PASSWORD is not configured; no administrator was seeded.")
        return

    existing = connection.execute(
        "SELECT id, role, is_active FROM users WHERE email = ? COLLATE NOCASE", (admin_email,)
    ).fetchone()
    if existing is None:
        connection.execute(
            """
            INSERT INTO users (full_name, email, student_id, department, password_hash, role, is_active)
            VALUES (?, ?, NULL, 'Administration', ?, 'admin', 1)
            """,
            (
                current_app.config.get("ADMIN_NAME") or "Campus Admin",
                admin_email,
                generate_password_hash(admin_password),
            ),
        )
        connection.commit()
    elif existing["role"] != "admin":
        # Never silently escalate a student account. Surface the misconfiguration clearly.
        current_app.logger.error(
            "ADMIN_EMAIL (%s) already belongs to a non-admin account; administrator was not seeded.",
            admin_email,
        )


def init_app(app) -> None:
    app.teardown_appcontext(close_db)


def row_to_dict(row: sqlite3.Row | None) -> dict | None:
    return dict(row) if row is not None else None


def rows_to_dicts(rows) -> list[dict]:
    return [dict(row) for row in rows]
