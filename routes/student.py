"""Student dashboard, reporting, browsing, item details and match pages."""

from __future__ import annotations

from datetime import datetime

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from models.claim import Claim
from models.item import (
    CATEGORIES,
    ITEM_STATUSES,
    ITEM_TYPES,
    SORT_OPTIONS,
    Item,
)
from services.activity import log_activity
from services.helpers import build_pagination, parse_date, safe_int
from services.item_form import validate_item_submission
from services.matching import find_matches, match_overview, process_new_item_matches
from services.notification import recent_for_user
from services.security import login_required
from services.uploads import delete_item_image

bp = Blueprint("student", __name__)


def _greeting() -> str:
    hour = datetime.now().hour
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


@bp.route("/dashboard")
@login_required
def dashboard():
    item_stats = Item.stats()
    claim_stats = Claim.stats()
    grouped, potential_count = match_overview(g.user["id"], limit_per_item=10)
    my_items = Item.get_user_items(g.user["id"])[:5]
    recent_items = Item.recent_items(limit=6)
    notifications = recent_for_user(g.user["id"], limit=4)
    my_claim_count = len(Claim.list_for_user(g.user["id"]))
    return render_template(
        "dashboard.html",
        item_stats=item_stats,
        claim_stats=claim_stats,
        potential_count=potential_count,
        match_groups=grouped[:2],
        my_items=my_items,
        recent_items=recent_items,
        notifications=notifications,
        my_claim_count=my_claim_count,
        greeting=_greeting(),
    )


@bp.route("/report/lost", methods=["GET", "POST"])
@bp.route("/report/found", methods=["GET", "POST"])
@login_required
def report_item(item_type: str | None = None):
    item_type = item_type or request.path.rstrip("/").rsplit("/", 1)[-1]
    if item_type not in ITEM_TYPES:
        abort(404)

    is_lost = item_type == "lost"
    label = "Lost" if is_lost else "Found"
    errors: dict[str, str] = {}
    form_data: dict = {"event_date": datetime.now().strftime("%Y-%m-%d")}

    if request.method == "POST":
        data, errors, image_filename, _new_image = validate_item_submission(request.form, request.files)
        form_data = {**data}

        if not errors:
            try:
                item_id = Item.create(
                    user_id=g.user["id"],
                    item_type=item_type,
                    name=data["name"],
                    category=data["category"],
                    description=data["description"],
                    color=data["color"],
                    location=data["location"],
                    event_date=data["event_date"],
                    identifying_details=data["identifying_details"] or None,
                    image_filename=image_filename,
                )
            except Exception:
                if image_filename:
                    delete_item_image(image_filename)
                raise

            log_activity(
                g.user["id"],
                f"Reported a {item_type} item",
                "item",
                item_id,
                data["name"],
            )
            matched_alerts = process_new_item_matches(item_id)
            if matched_alerts:
                flash(
                    f"{label} item reported successfully. Our matching engine found potential matches — review them below.",
                    "success",
                )
                return redirect(url_for("student.matches"))
            flash(
                f"{label} item reported successfully. We'll alert you when a similar item is posted.",
                "success",
            )
            return redirect(url_for("student.item_details", item_id=item_id))
        flash("Please review the highlighted fields and try again.", "danger")

    return render_template(
        "report_item.html",
        item_type=item_type,
        label=label,
        errors=errors,
        form_data=form_data,
        admin_edit=False,
        item=None,
    )


def _browse_filters(args) -> dict:
    filters = {
        "q": (args.get("q") or "").strip()[:100],
        "category": args.get("category") if args.get("category") in CATEGORIES else "",
        "location": (args.get("location") or "").strip()[:120],
        "type": args.get("type") if args.get("type") in ITEM_TYPES else "",
        "status": args.get("status") if args.get("status") in {"open", "pending_claim", "returned"} else "",
        "sort": args.get("sort") if args.get("sort") in SORT_OPTIONS else "newest",
        "date_from": "",
        "date_to": "",
        "mine": args.get("mine") == "1",
    }
    parsed_from = parse_date(args.get("date_from"))
    parsed_to = parse_date(args.get("date_to"))
    if parsed_from and parsed_to and parsed_from > parsed_to:
        parsed_from, parsed_to = parsed_to, parsed_from
    if parsed_from:
        filters["date_from"] = parsed_from.isoformat()
    if parsed_to:
        filters["date_to"] = parsed_to.isoformat()
    return filters


@bp.route("/browse")
@login_required
def browse():
    filters = _browse_filters(request.args)
    page = safe_int(request.args.get("page"), 1)
    per_page = 9
    query_filters = {**filters, "include_archived": True}
    if filters["mine"]:
        query_filters["user_id"] = g.user["id"]
    items, total = Item.list_items(query_filters, page=page, per_page=per_page)
    pagination = build_pagination(
        page, per_page, total, endpoint="student.browse", query_args=request.args.to_dict()
    )
    # The page number may have been clamped by build_pagination.
    if pagination["page"] != page:
        items, total = Item.list_items(query_filters, page=pagination["page"], per_page=per_page)

    return render_template(
        "browse_items.html",
        items=items,
        filters=filters,
        pagination=pagination,
        locations=Item.location_options(),
        active_filter_count=sum(
            1 for key in ("q", "category", "location", "type", "status", "date_from", "date_to") if filters[key]
        ),
    )


@bp.route("/items/<int:item_id>")
@login_required
def item_details(item_id: int):
    item = Item.get_by_id(item_id)
    if item is None:
        abort(404)

    is_owner = item["user_id"] == g.user["id"]
    is_admin = g.user["role"] == "admin"
    can_view_private = is_owner or is_admin

    pending_claim = None
    can_claim = False
    my_lost_items = []
    if (
        item["type"] == "found"
        and not is_owner
        and not is_admin
        and item["status"] in {"open", "pending_claim"}
    ):
        pending_claim = Claim.pending_for(item_id, g.user["id"])
        can_claim = pending_claim is None
        my_lost_items = Item.get_user_items(
            g.user["id"], statuses=("open", "pending_claim"), item_type="lost"
        )

    matches = []
    if can_view_private and item["status"] in {"open", "pending_claim"}:
        matches = find_matches(item, limit=3)

    return render_template(
        "item_details.html",
        item=item,
        is_owner=is_owner,
        is_admin=is_admin,
        can_view_private=can_view_private,
        pending_claim=pending_claim,
        can_claim=can_claim,
        my_lost_items=my_lost_items,
        matches=matches,
    )


@bp.route("/matches")
@login_required
def matches():
    grouped, total = match_overview(g.user["id"], limit_per_item=6)
    return render_template("matches.html", match_groups=grouped, total_matches=total)
