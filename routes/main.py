"""Public landing page and health check."""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template

from models.claim import Claim
from models.item import Item
from models.user import User

bp = Blueprint("main", __name__)


@bp.route("/")
def index():
    item_stats = Item.stats()
    claim_stats = Claim.stats()
    return render_template(
        "index.html",
        item_stats=item_stats,
        returned_count=claim_stats["approved"],
        student_count=User.count_students(),
        category_counts=Item.category_counts()[:6],
    )


@bp.route("/health")
def health():
    return jsonify({"status": "ok"})
