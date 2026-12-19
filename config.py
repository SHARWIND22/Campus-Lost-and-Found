"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
import secrets
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Base configuration shared by development and production runs."""

    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

    # Paths
    DATABASE = os.environ.get("DATABASE_PATH", str(BASE_DIR / "instance" / "database.db"))
    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", str(BASE_DIR / "static" / "uploads"))

    # Seeded administrator (created by init_db when ADMIN_PASSWORD is configured)
    ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@mite.edu.in").strip().lower()
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
    ADMIN_NAME = os.environ.get("ADMIN_NAME", "Campus Admin").strip() or "Campus Admin"

    # Upload limits and image validation
    MAX_CONTENT_LENGTH = 8 * 1024 * 1024  # whole request, including form fields
    MAX_IMAGE_SIZE = 5 * 1024 * 1024  # single image
    MAX_IMAGE_PIXELS = 40_000_000
    MAX_IMAGE_DIMENSION = 1600
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # Session security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)
    REMEMBER_COOKIE_HTTPONLY = True

    # CSRF protection is enabled in all normal runs
    CSRF_ENABLED = True

    # Pagination
    ITEMS_PER_PAGE = 9
    TABLE_PER_PAGE = 12

    APP_TIMEZONE = os.environ.get("APP_TIMEZONE", "Asia/Kolkata")
    JSON_SORT_KEYS = False
