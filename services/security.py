"""Session authentication, role decorators and CSRF protection."""

from __future__ import annotations

import hmac
import secrets
from functools import wraps
from urllib.parse import urlparse

from flask import abort, current_app, flash, g, redirect, request, session, url_for

from models.user import User

CSRF_SESSION_KEY = "_csrf_token"
CSRF_FORM_FIELD = "_csrf_token"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS", "TRACE"}


def get_csrf_token() -> str:
    """Return (and lazily create) the CSRF token bound to the current session."""
    token = session.get(CSRF_SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[CSRF_SESSION_KEY] = token
    return token


def validate_csrf() -> None:
    if not current_app.config.get("CSRF_ENABLED", True) or request.method in SAFE_METHODS:
        return
    expected = session.get(CSRF_SESSION_KEY)
    supplied = request.form.get(CSRF_FORM_FIELD) or request.headers.get("X-CSRF-Token")
    if not expected or not supplied or not hmac.compare_digest(str(expected), str(supplied)):
        abort(400, description="Your form session expired. Please refresh the page and try again.")


def load_current_user() -> None:
    g.user = None
    user_id = session.get("user_id")
    if not user_id:
        return
    user = User.get_by_id(int(user_id))
    if user is None or not user["is_active"]:
        session.clear()
        if user is not None:
            flash("Your account has been deactivated. Please contact the administrator.", "warning")
        return
    g.user = user


def log_in_user(user_id: int) -> None:
    """Start a fresh authenticated session to prevent session fixation."""
    session.clear()
    session["user_id"] = int(user_id)
    session.permanent = True
    session[CSRF_SESSION_KEY] = secrets.token_urlsafe(32)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("user") is None:
            if request.method == "GET":
                flash("Please sign in to continue.", "info")
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("user") is None:
            flash("Please sign in to continue.", "info")
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
        if g.user["role"] != "admin":
            abort(403)
        return view(*args, **kwargs)

    return wrapped


def is_safe_next(target: str | None) -> bool:
    """Allow only same-site relative paths in ?next= redirects."""
    if not target or not target.startswith("/") or target.startswith("//") or "\\" in target:
        return False
    parsed = urlparse(target)
    return parsed.scheme == "" and parsed.netloc == ""


def redirect_back(default_endpoint: str = "student.dashboard"):
    target = request.form.get("next") or request.args.get("next")
    if is_safe_next(target):
        return redirect(target)
    return redirect(url_for(default_endpoint))


def init_security(app) -> None:
    app.before_request(load_current_user)
    app.before_request(validate_csrf)
