"""Ownership claim submission and private claim pages."""

from __future__ import annotations

import sqlite3

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from models.claim import Claim
from models.item import Item
from services.activity import log_activity
from services.notification import create_notification, notify_admins
from services.security import login_required

bp = Blueprint("claims", __name__)


@bp.route("/claims")
@login_required
def claims_list():
    if g.user["role"] == "admin":
        return redirect(url_for("admin.claims"))
    user_claims = Claim.list_for_user(g.user["id"])
    return render_template("claims.html", claims=user_claims)


@bp.route("/claims/<int:claim_id>")
@login_required
def claim_detail(claim_id: int):
    claim = Claim.get_by_id(claim_id)
    if claim is None:
        abort(404)
    # Only the claimant or an administrator may view a claim.
    if claim["claimant_id"] != g.user["id"] and g.user["role"] != "admin":
        abort(403)
    return render_template("claim_details.html", claim=claim)


@bp.route("/items/<int:item_id>/claim", methods=["POST"])
@login_required
def submit_claim(item_id: int):
    item = Item.get_by_id(item_id)
    if item is None:
        abort(404)

    detail_url = url_for("student.item_details", item_id=item_id) + "#claim"

    if g.user["role"] != "student":
        flash("Only student accounts can submit ownership claims.", "warning")
        return redirect(detail_url)
    if item["type"] != "found":
        flash("Ownership claims can only be submitted for found items.", "danger")
        return redirect(detail_url)
    if item["user_id"] == g.user["id"]:
        flash("You cannot claim an item that you reported as found.", "warning")
        return redirect(detail_url)
    if item["status"] not in {"open", "pending_claim"}:
        flash("This item is no longer accepting ownership claims.", "warning")
        return redirect(url_for("student.item_details", item_id=item_id))

    if Claim.pending_for(item_id, g.user["id"]):
        flash("You already have a pending claim for this item. Our team will review it soon.", "info")
        return redirect(url_for("claims.claim_detail", claim_id=Claim.pending_for(item_id, g.user["id"])["id"]))

    message = (request.form.get("message") or "").strip()
    supporting_info = (request.form.get("supporting_info") or "").strip()
    lost_item_raw = (request.form.get("lost_item_id") or "").strip()
    errors = []
    lost_item_id = None

    if not (15 <= len(message) <= 1500):
        errors.append("Describe your ownership evidence in 15 to 1500 characters.")
    if len(supporting_info) > 1000:
        errors.append("Supporting information cannot exceed 1000 characters.")
    if lost_item_raw:
        try:
            lost_item_id = int(lost_item_raw)
        except ValueError:
            errors.append("The selected lost report is invalid.")
        else:
            lost_item = Item.get_by_id(lost_item_id)
            if (
                lost_item is None
                or lost_item["user_id"] != g.user["id"]
                or lost_item["type"] != "lost"
            ):
                errors.append("You can only link one of your own lost item reports.")
                lost_item_id = None

    if errors:
        for error in errors:
            flash(error, "danger")
        return redirect(detail_url)

    try:
        claim_id = Claim.create(
            item_id=item_id,
            claimant_id=g.user["id"],
            lost_item_id=lost_item_id,
            message=message,
            supporting_info=supporting_info or None,
        )
    except sqlite3.IntegrityError:
        flash("You already have a pending claim for this item. Our team will review it soon.", "info")
        return redirect(detail_url)

    if item["status"] == "open":
        Item.set_status(item_id, "pending_claim")

    claimant_name = g.user["full_name"]
    create_notification(
        item["user_id"],
        "Ownership claim received",
        f"{claimant_name} submitted an ownership claim for “{item['name']}”, which you reported as found. "
        "A campus administrator will verify it before any handover.",
        "claim",
        f"/items/{item_id}",
    )
    notify_admins(
        "New ownership claim to review",
        f"{claimant_name} submitted a claim for “{item['name']}”. Review the evidence and approve or reject it.",
        "claim",
        f"/admin/claims/{claim_id}",
    )
    log_activity(g.user["id"], "Submitted an ownership claim", "claim", claim_id, item["name"])
    flash("Your ownership claim was submitted. You can track its status here.", "success")
    return redirect(url_for("claims.claim_detail", claim_id=claim_id))
