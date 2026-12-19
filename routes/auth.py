"""Student registration, login and logout."""

from __future__ import annotations

import re
import sqlite3

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from models.user import User
from services.activity import log_activity
from services.security import is_safe_next, log_in_user, login_required

bp = Blueprint("auth", __name__)

DEPARTMENTS = [
    "Computer Science & Engineering",
    "Information Science & Engineering",
    "Artificial Intelligence & Machine Learning",
    "Electronics & Communication Engineering",
    "Electrical & Electronics Engineering",
    "Mechanical Engineering",
    "Civil Engineering",
    "Aeronautical Engineering",
    "Computer Applications (BCA / MCA)",
    "Management Studies",
    "Other",
]

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z .'-]{1,79}$")
STUDENT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9/-]{2,19}$")


def _dashboard_url(user) -> str:
    return url_for("admin.dashboard") if user["role"] == "admin" else url_for("student.dashboard")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.get("user") is not None:
        return redirect(_dashboard_url(g.user))

    errors: dict[str, str] = {}
    data = {"full_name": "", "email": "", "student_id": "", "department": "", "phone": ""}

    if request.method == "POST":
        data = {
            "full_name": " ".join((request.form.get("full_name") or "").split()),
            "email": (request.form.get("email") or "").strip().lower(),
            "student_id": (request.form.get("student_id") or "").strip().upper(),
            "department": (request.form.get("department") or "").strip(),
            "phone": (request.form.get("phone") or "").strip(),
        }
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm_password") or ""

        if not NAME_RE.fullmatch(data["full_name"]):
            errors["full_name"] = "Enter your full name using letters, spaces, dots, apostrophes or hyphens."
        if not EMAIL_RE.fullmatch(data["email"]) or len(data["email"]) > 120:
            errors["email"] = "Enter a valid email address."
        if not STUDENT_ID_RE.fullmatch(data["student_id"]):
            errors["student_id"] = "Student ID must be 3–20 letters, numbers, slashes or hyphens."
        if data["department"] not in DEPARTMENTS:
            errors["department"] = "Please choose your department."
        if data["phone"]:
            digits = re.sub(r"\D", "", data["phone"])
            if not re.fullmatch(r"[0-9+\-\s]{10,16}", data["phone"]) or not (10 <= len(digits) <= 13):
                errors["phone"] = "Enter a valid phone number with 10–13 digits, or leave it blank."

        if len(password) < 8 or len(password) > 128:
            errors["password"] = "Password must be at least 8 characters long."
        elif not (re.search(r"[a-z]", password) and re.search(r"[A-Z]", password) and re.search(r"\d", password)):
            errors["password"] = "Use at least one uppercase letter, one lowercase letter and one number."
        if password != confirm:
            errors["confirm_password"] = "The two passwords do not match."
        if not request.form.get("terms"):
            errors["terms"] = "Please confirm that the information you provide is accurate."

        if "email" not in errors and User.email_exists(data["email"]):
            errors["email"] = "An account with this email already exists. Try signing in instead."
        if "student_id" not in errors and User.student_id_exists(data["student_id"]):
            errors["student_id"] = "This student ID is already registered."

        if not errors:
            try:
                user_id = User.create(
                    full_name=data["full_name"],
                    email=data["email"],
                    password_hash=generate_password_hash(password),
                    student_id=data["student_id"],
                    department=data["department"],
                    phone=data["phone"] or None,
                    role="student",
                )
            except sqlite3.IntegrityError:
                errors["form"] = "An account with these details already exists. Please sign in instead."
            else:
                log_activity(user_id, "Registered a new student account", "user", user_id)
                log_in_user(user_id)
                flash(f"Welcome to MITE Lost & Found, {data['full_name'].split()[0]}! Your student account is ready.", "success")
                return redirect(url_for("student.dashboard"))

        if errors:
            flash("Please review the highlighted fields and try again.", "danger")

    return render_template("register.html", errors=errors, data=data, departments=DEPARTMENTS)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.get("user") is not None:
        return redirect(_dashboard_url(g.user))

    next_url = request.values.get("next") or ""
    email = ""

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        user = User.get_by_email(email)

        if not email or not password:
            flash("Enter both your email address and password.", "danger")
        elif user is None or not check_password_hash(user["password_hash"], password):
            # Generic message avoids revealing whether an email is registered.
            flash("Incorrect email or password. Please try again.", "danger")
        elif not user["is_active"]:
            flash("Your account has been deactivated. Please contact the campus administrator.", "warning")
        else:
            log_in_user(user["id"])
            log_activity(user["id"], "Signed in", "user", user["id"])
            flash(f"Welcome back, {user['full_name'].split()[0]}!", "success")
            if is_safe_next(next_url):
                return redirect(next_url)
            return redirect(_dashboard_url(user))

    return render_template("login.html", email=email, next_url=next_url)


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    user_id = g.user["id"]
    log_activity(user_id, "Signed out", "user", user_id)
    session.clear()
    flash("You have been signed out securely.", "info")
    return redirect(url_for("main.index"))
