"""Application entry point for the MITE Campus Lost & Found Management System."""

from __future__ import annotations

import os
from datetime import date

from flask import Flask, g, render_template, request
from werkzeug.exceptions import HTTPException

from config import Config
from models.claim import Claim
from models.database import close_db, init_app as init_database, init_db
from models.item import (
    CATEGORIES,
    CATEGORY_ICONS,
    COLORS,
    ITEM_STATUSES,
    ITEM_TYPES,
    LOCATION_SUGGESTIONS,
    SORT_OPTIONS,
    STATUS_META,
)
from routes import admin, auth, claims, main, notifications, student
from services.helpers import (
    build_pagination,
    first_name,
    format_date,
    format_datetime,
    initials,
    time_ago,
)
from services.notification import recent_for_user, unread_count
from services.security import get_csrf_token, init_security

SORT_LABELS = {
    "newest": "Newest reports first",
    "oldest": "Oldest reports first",
    "date_desc": "Date lost / found: latest",
    "date_asc": "Date lost / found: earliest",
    "name_asc": "Item name (A–Z)",
}


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    # Ensure runtime directories exist (helpful on a clean checkout).
    from pathlib import Path

    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)

    init_database(app)
    init_security(app)

    # Blueprints
    app.register_blueprint(main.bp)
    app.register_blueprint(auth.bp)
    app.register_blueprint(student.bp)
    app.register_blueprint(claims.bp)
    app.register_blueprint(notifications.bp)
    app.register_blueprint(admin.bp)

    # Template filters
    app.jinja_env.filters["time_ago"] = time_ago
    app.jinja_env.filters["format_date"] = format_date
    app.jinja_env.filters["format_datetime"] = format_datetime
    app.jinja_env.filters["initials"] = initials
    app.jinja_env.filters["first_name"] = first_name

    @app.context_processor
    def inject_globals():
        user = g.get("user")
        unread = unread_count(user["id"]) if user else 0
        nav_notifications = recent_for_user(user["id"], limit=5) if user else []
        return {
            "current_user": user,
            "unread_count": unread,
            "nav_notifications": nav_notifications,
            "csrf_token": get_csrf_token,
            "categories": CATEGORIES,
            "colors": COLORS,
            "location_suggestions": LOCATION_SUGGESTIONS,
            "category_icons": CATEGORY_ICONS,
            "status_meta": STATUS_META,
            "item_types": ITEM_TYPES,
            "item_statuses": ITEM_STATUSES,
            "sort_labels": SORT_LABELS,
            "current_year": date.today().year,
            "today": date.today().isoformat(),
            "app_name": "MITE Lost & Found",
        }

    @app.after_request
    def set_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if response.mimetype == "text/html":
            response.headers.setdefault("Cache-Control", "no-store, max-age=0")
        return response

    @app.errorhandler(400)
    def bad_request(error):
        message = getattr(error, "description", None) or "The request could not be processed."
        if not isinstance(error, HTTPException) or message.startswith("The browser") or "session" in message.lower():
            message = "Your form session may have expired. Go back, refresh the page and try again."
        return render_template("errors/error.html", code=400, title="Invalid request", message=message), 400

    @app.errorhandler(403)
    def forbidden(_error):
        return (
            render_template(
                "errors/error.html",
                code=403,
                title="Access restricted",
                message="You do not have permission to open this page or view these details.",
            ),
            403,
        )

    @app.errorhandler(404)
    def not_found(_error):
        return (
            render_template(
                "errors/error.html",
                code=404,
                title="Page not found",
                message="The page or item you are looking for may have been moved, archived or removed.",
            ),
            404,
        )

    @app.errorhandler(413)
    def upload_too_large(_error):
        return (
            render_template(
                "errors/error.html",
                code=413,
                title="Upload too large",
                message="That upload is too large. Photos must be 5 MB or smaller and the whole form must stay under 8 MB.",
            ),
            413,
        )

    @app.errorhandler(500)
    def server_error(_error):
        connection = g.get("db")
        if connection is not None:
            try:
                connection.rollback()
            except Exception:
                pass
        return (
            render_template(
                "errors/error.html",
                code=500,
                title="Something went wrong",
                message="An unexpected error occurred on our side. Please try again in a moment.",
            ),
            500,
        )

    @app.cli.command("init-db")
    def init_db_command():
        """Create database tables and seed the administrator account."""
        with app.app_context():
            init_db()
        print("Database initialised.")

    # Make sure the schema and administrator exist on a fresh installation.
    with app.app_context():
        init_db()

    return app


app = create_app()


if __name__ == "__main__":
    app.run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG", "0") == "1",
    )
