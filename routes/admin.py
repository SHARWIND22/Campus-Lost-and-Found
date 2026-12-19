"""Administrator dashboard, item management, claim verification and user management."""

from __future__ import annotations

from flask import (
    Blueprint,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)

from models.claim import Claim
from models.item import (
    CATEGORIES,
    ITEM_STATUSES,
    ITEM_TYPES,
    SORT_OPTIONS,
    STATUS_META,
    Item,
)
from models.user import User
from services.activity import list_activities, log_activity, recent_activities
from services.helpers import build_pagination, safe_int
from services.item_form import validate_item_submission
from services.notification import create_notification
from services.security import is_safe_next, redirect_back
from services.uploads import delete_item_image

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.before_request
def protect_admin_area():
    if g.get("user") is None:
        flash("Please sign in with an administrator account to continue.", "info")
        return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
    if g.user["role"] != "admin":
        abort(403)


@bp.route("")
def dashboard():
    item_stats = Item.stats()
    claim_stats = Claim.stats()
    user_counts = User.counts()
    charts = {
        "daily": Item.daily_counts(14),
        "categories": Item.category_counts(),
        "claims": {
            "pending": claim_stats["pending"],
            "approved": claim_stats["approved"],
            "rejected": claim_stats["rejected"],
        },
    }
    pending_claims = Claim.list_all("pending", "", page=1, per_page=4)[0]
    recent_items = Item.recent_items(limit=5, include_archived=True)
    activities = recent_activities(limit=8)
    return render_template(
        "admin/dashboard.html",
        item_stats=item_stats,
        claim_stats=claim_stats,
        user_counts=user_counts,
        charts=charts,
        pending_claims=pending_claims,
        recent_items=recent_items,
        activities=activities,
    )


# ---------------------------------------------------------------------------
# User management
# ---------------------------------------------------------------------------


@bp.route("/users")
def users():
    search = (request.args.get("q") or "").strip()[:100]
    role = request.args.get("role") if request.args.get("role") in {"student", "admin"} else ""
    status = request.args.get("status") if request.args.get("status") in {"active", "inactive"} else ""
    page = safe_int(request.args.get("page"), 1)
    per_page = 12
    rows, total = User.list_users(search, role, status, page, per_page)
    pagination = build_pagination(page, per_page, total, endpoint="admin.users", query_args=request.args.to_dict())
    if pagination["page"] != page:
        rows, total = User.list_users(search, role, status, pagination["page"], per_page)
    return render_template(
        "admin/users.html",
        users=rows,
        pagination=pagination,
        search=search,
        role_filter=role,
        status_filter=status,
        user_counts=User.counts(),
    )


@bp.route("/users/<int:user_id>/toggle", methods=["POST"])
def toggle_user(user_id: int):
    target = User.get_by_id(user_id)
    if target is None:
        abort(404)
    if target["id"] == g.user["id"]:
        flash("You cannot deactivate your own administrator account.", "warning")
        return redirect_back("admin.users")
    if target["role"] == "admin" and target["is_active"] and User.count_admins() <= 1:
        flash("At least one active administrator must remain.", "warning")
        return redirect_back("admin.users")

    new_state = not bool(target["is_active"])
    User.set_active(user_id, new_state)
    action = "Activated user account" if new_state else "Deactivated user account"
    log_activity(g.user["id"], action, "user", user_id, target["full_name"])
    if new_state:
        create_notification(
            user_id,
            "Your account was reactivated",
            "A campus administrator reactivated your MITE Lost & Found account. You can sign in again.",
            "system",
        )
    flash(f"{target['full_name']}'s account has been {'activated' if new_state else 'deactivated'}.", "success")
    return redirect_back("admin.users")


@bp.route("/users/<int:user_id>/role", methods=["POST"])
def change_role(user_id: int):
    target = User.get_by_id(user_id)
    if target is None:
        abort(404)
    new_role = request.form.get("role")
    if new_role not in {"student", "admin"}:
        abort(400)
    if target["id"] == g.user["id"]:
        flash("You cannot change your own role. Ask another administrator to do it.", "warning")
        return redirect_back("admin.users")
    if target["role"] == "admin" and target["is_active"] and new_role == "student" and User.count_admins() <= 1:
        flash("At least one active administrator must remain.", "warning")
        return redirect_back("admin.users")
    if target["role"] != new_role:
        User.set_role(user_id, new_role)
        log_activity(g.user["id"], f"Changed account role to {new_role}", "user", user_id, target["full_name"])
        create_notification(
            user_id,
            "Your account role was updated",
            f"A campus administrator changed your account role to {new_role}.",
            "system",
        )
        flash(f"{target['full_name']} is now {'an administrator' if new_role == 'admin' else 'a student'}.", "success")
    return redirect_back("admin.users")


# ---------------------------------------------------------------------------
# Item / report management
# ---------------------------------------------------------------------------


def _admin_item_filters(args) -> dict:
    return {
        "q": (args.get("q") or "").strip()[:100],
        "type": args.get("type") if args.get("type") in ITEM_TYPES else "",
        "category": args.get("category") if args.get("category") in CATEGORIES else "",
        "status": args.get("status") if args.get("status") in ITEM_STATUSES else "",
        "sort": args.get("sort") if args.get("sort") in SORT_OPTIONS else "newest",
        "include_archived": True,
    }


@bp.route("/items")
def items():
    filters = _admin_item_filters(request.args)
    page = safe_int(request.args.get("page"), 1)
    per_page = 12
    rows, total = Item.list_items(filters, page=page, per_page=per_page)
    pagination = build_pagination(page, per_page, total, endpoint="admin.items", query_args=request.args.to_dict())
    if pagination["page"] != page:
        rows, total = Item.list_items(filters, page=pagination["page"], per_page=per_page)
    return render_template(
        "admin/items.html",
        items=rows,
        filters=filters,
        pagination=pagination,
        total=total,
    )


@bp.route("/items/<int:item_id>/edit", methods=["GET", "POST"])
def edit_item(item_id: int):
    item = Item.get_by_id(item_id)
    if item is None:
        abort(404)

    errors: dict[str, str] = {}
    form_data: dict = dict(item)
    return_to = request.values.get("return_to") or url_for("admin.items")
    if not is_safe_next(return_to):
        return_to = url_for("admin.items")

    if request.method == "POST":
        data, errors, final_image, new_image = validate_item_submission(
            request.form, request.files, existing_image=item["image_filename"]
        )
        form_data = {**dict(item), **data}
        if not errors:
            Item.update(
                item_id,
                {
                    "name": data["name"],
                    "category": data["category"],
                    "description": data["description"],
                    "color": data["color"],
                    "location": data["location"],
                    "event_date": data["event_date"],
                    "identifying_details": data["identifying_details"] or None,
                    "image_filename": final_image,
                },
            )
            if new_image and item["image_filename"] and new_image != item["image_filename"]:
                delete_item_image(item["image_filename"])
            log_activity(g.user["id"], "Edited an item report", "item", item_id, data["name"])
            create_notification(
                item["user_id"],
                "Your report was updated",
                f"An administrator updated the details of your {item['type']} report “{data['name']}”.",
                "status",
                f"/items/{item_id}",
            )
            flash("Item report updated successfully.", "success")
            return redirect(return_to)
        flash("Please review the highlighted fields and try again.", "danger")

    return render_template(
        "report_item.html",
        item_type=item["type"],
        label="Lost" if item["type"] == "lost" else "Found",
        errors=errors,
        form_data=form_data,
        admin_edit=True,
        item=item,
        return_to=return_to,
    )


@bp.route("/items/<int:item_id>/status", methods=["POST"])
def update_item_status(item_id: int):
    item = Item.get_by_id(item_id)
    if item is None:
        abort(404)
    status = request.form.get("status")
    if status not in ITEM_STATUSES:
        abort(400)
    if status != item["status"]:
        Item.set_status(item_id, status)
        messages = {
            "open": f"“{item['name']}” has been reopened for matching and ownership claims.",
            "pending_claim": f"“{item['name']}” now has an ownership claim under review.",
            "returned": f"“{item['name']}” has been marked as returned. Thank you for the update.",
            "archived": f"“{item['name']}” was archived by a campus administrator and is hidden from the public board.",
        }
        create_notification(
            item["user_id"],
            "Report status updated",
            messages[status],
            "status",
            f"/items/{item_id}" if status != "archived" else "/browse",
        )
        log_activity(
            g.user["id"],
            "Updated item status",
            "item",
            item_id,
            f"{item['name']}: {item['status']} → {status}",
        )
        flash(f"“{item['name']}” is now marked as {STATUS_META[status]['label'].lower()}.", "success")
    else:
        flash("No status change was needed.", "info")
    return redirect_back("admin.items")


@bp.route("/items/<int:item_id>/delete", methods=["POST"])
def delete_item(item_id: int):
    item = Item.get_by_id(item_id)
    if item is None:
        abort(404)
    name, image, owner_id = item["name"], item["image_filename"], item["user_id"]
    Item.delete(item_id)
    delete_item_image(image)
    log_activity(g.user["id"], "Deleted an item report", "item", item_id, name)
    create_notification(
        owner_id,
        "Your report was removed",
        f"An administrator removed your {item['type']} report “{name}”. Contact the campus lost & found desk if you have questions.",
        "status",
        "/browse",
    )
    flash(f"“{name}” and its related claims were permanently deleted.", "success")
    return redirect_back("admin.items")


# ---------------------------------------------------------------------------
# Claim verification
# ---------------------------------------------------------------------------


@bp.route("/claims")
def claims():
    status = request.args.get("status") if request.args.get("status") in {"pending", "approved", "rejected"} else ""
    search = (request.args.get("q") or "").strip()[:100]
    page = safe_int(request.args.get("page"), 1)
    per_page = 12
    rows, total = Claim.list_all(status, search, page, per_page)
    pagination = build_pagination(page, per_page, total, endpoint="admin.claims", query_args=request.args.to_dict())
    if pagination["page"] != page:
        rows, total = Claim.list_all(status, search, pagination["page"], per_page)
    return render_template(
        "admin/claims.html",
        claims=rows,
        claim_stats=Claim.stats(),
        status_filter=status,
        search=search,
        pagination=pagination,
        total=total,
    )


@bp.route("/claims/<int:claim_id>")
def claim_detail(claim_id: int):
    claim = Claim.get_by_id(claim_id)
    if claim is None:
        abort(404)
    item = Item.get_by_id(claim["item_id"])
    return render_template("admin/claim_details.html", claim=claim, item=item)


@bp.route("/claims/<int:claim_id>/review", methods=["POST"])
def review_claim(claim_id: int):
    decision = request.form.get("decision")
    if decision not in {"approved", "rejected"}:
        abort(400)
    note = (request.form.get("admin_note") or "").strip()
    if len(note) > 1000:
        flash("The reviewer note cannot exceed 1000 characters.", "danger")
        return redirect(url_for("admin.claim_detail", claim_id=claim_id))

    claim, changed, reason = Claim.review(claim_id, decision, note, g.user["id"])
    if claim is None:
        abort(404)
    if not changed:
        if reason == "already_reviewed":
            flash("This claim has already been reviewed and cannot be changed.", "warning")
        elif reason == "item_unavailable":
            flash("This item is no longer available for handover, so the claim cannot be approved.", "warning")
        else:
            flash("The claim could not be updated.", "warning")
    elif decision == "approved":
        flash("Claim approved. The item is marked as returned and both students have been notified.", "success")
    else:
        flash("Claim rejected. The claimant and item reporter have been notified.", "success")
    return redirect(url_for("admin.claim_detail", claim_id=claim_id))


@bp.route("/activity")
def activity():
    page = safe_int(request.args.get("page"), 1)
    per_page = 15
    rows, total = list_activities(page, per_page)
    pagination = build_pagination(page, per_page, total, endpoint="admin.activity", query_args=request.args.to_dict())
    if pagination["page"] != page:
        rows, total = list_activities(pagination["page"], per_page)
    return render_template("admin/activity.html", activities=rows, pagination=pagination)
