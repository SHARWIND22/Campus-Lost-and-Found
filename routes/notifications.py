"""In-app notification centre."""

from __future__ import annotations

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from services.notification import (
    get_for_user,
    list_for_user,
    mark_all_read,
    mark_read,
    unread_count,
)
from services.security import is_safe_next, login_required

bp = Blueprint("notifications", __name__, url_prefix="/notifications")


@bp.route("")
@login_required
def index():
    notifications = list_for_user(g.user["id"])
    return render_template(
        "notifications.html",
        notifications=notifications,
        unread=unread_count(g.user["id"]),
    )


@bp.route("/<int:notification_id>/open")
@login_required
def open_notification(notification_id: int):
    notification = get_for_user(notification_id, g.user["id"])
    if notification is None:
        abort(404)
    mark_read(notification_id, g.user["id"])
    target = notification["link"]
    if target and is_safe_next(target):
        return redirect(target)
    return redirect(url_for("notifications.index"))


@bp.route("/<int:notification_id>/read", methods=["POST"])
@login_required
def read_notification(notification_id: int):
    notification = get_for_user(notification_id, g.user["id"])
    if notification is None:
        abort(404)
    mark_read(notification_id, g.user["id"])
    next_url = request.form.get("next")
    if is_safe_next(next_url):
        return redirect(next_url)
    return redirect(url_for("notifications.index"))


@bp.route("/read-all", methods=["POST"])
@login_required
def read_all():
    count = mark_all_read(g.user["id"])
    flash(f"Marked {count} notification{'s' if count != 1 else ''} as read." if count else "You're all caught up.", "success")
    next_url = request.form.get("next")
    if is_safe_next(next_url):
        return redirect(next_url)
    return redirect(url_for("notifications.index"))
