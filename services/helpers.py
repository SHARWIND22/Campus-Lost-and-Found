"""Small formatting, pagination and date helpers used across blueprints and templates."""

from __future__ import annotations

import math
from datetime import date, datetime

DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def now_str() -> str:
    return datetime.now().strftime(DATETIME_FORMAT)


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    for fmt in (DATETIME_FORMAT, "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(value)[:19], fmt)
        except (TypeError, ValueError):
            continue
    return None


def format_date(value, fallback: str = "—") -> str:
    if not value:
        return fallback
    if isinstance(value, (date, datetime)):
        return value.strftime("%d %b %Y")
    parsed = parse_datetime(str(value))
    return parsed.strftime("%d %b %Y") if parsed else str(value)


def format_datetime(value, fallback: str = "—") -> str:
    if not value:
        return fallback
    parsed = parse_datetime(str(value))
    return parsed.strftime("%d %b %Y, %I:%M %p").replace(" 0", " ") if parsed else str(value)


def time_ago(value) -> str:
    parsed = parse_datetime(str(value)) if value else None
    if parsed is None:
        return "—"
    delta = datetime.now() - parsed
    seconds = int(delta.total_seconds())
    if seconds < 45:
        return "Just now"
    if seconds < 3600:
        minutes = max(seconds // 60, 1)
        return f"{minutes} min ago"
    if seconds < 86400:
        hours = seconds // 3600
        return f"{hours} hr{'s' if hours != 1 else ''} ago"
    if seconds < 7 * 86400:
        days = seconds // 86400
        return f"{days} day{'s' if days != 1 else ''} ago"
    return parsed.strftime("%d %b %Y")


def initials(name: str | None) -> str:
    parts = [part for part in (name or "").replace(".", " ").split() if part]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def first_name(name: str | None) -> str:
    return (name or "there").strip().split()[0]


def build_pagination(
    page: int,
    per_page: int,
    total: int,
    endpoint: str | None = None,
    query_args: dict | None = None,
) -> dict:
    pages = max(1, math.ceil(total / per_page)) if per_page else 1
    page = min(max(page, 1), pages)
    window = sorted({1, pages, *range(max(1, page - 2), min(pages, page + 2) + 1)})
    numbers: list[int | None] = []
    previous = 0
    for number in window:
        if previous and number - previous > 1:
            numbers.append(None)
        numbers.append(number)
        previous = number

    page_urls: dict[int, str] = {}
    prev_url = next_url = None
    if endpoint:
        from flask import url_for

        base_args = {
            key: value for key, value in (query_args or {}).items() if key != "page" and value not in (None, "")
        }
        page_urls = {number: url_for(endpoint, **{**base_args, "page": number}) for number in window}
        if page > 1:
            prev_url = url_for(endpoint, **{**base_args, "page": page - 1})
        if page < pages:
            next_url = url_for(endpoint, **{**base_args, "page": page + 1})

    return {
        "page": page,
        "per_page": per_page,
        "total": total,
        "pages": pages,
        "has_prev": page > 1,
        "has_next": page < pages,
        "prev_num": page - 1,
        "next_num": page + 1,
        "start": 0 if total == 0 else (page - 1) * per_page + 1,
        "end": min(page * per_page, total),
        "numbers": numbers,
        "page_urls": page_urls,
        "prev_url": prev_url,
        "next_url": next_url,
    }


def safe_int(value, default: int = 1, minimum: int = 1, maximum: int = 100000) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return min(max(number, minimum), maximum)


def json_safe_rows(rows) -> list[dict]:
    return [dict(row) for row in rows]
