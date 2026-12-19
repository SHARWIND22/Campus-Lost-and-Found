"""Shared server-side validation for lost/found report forms."""

from __future__ import annotations

from datetime import date, timedelta

from models.item import CATEGORIES
from services.uploads import UploadError, save_item_image


def validate_item_submission(form, files, existing_image: str | None = None):
    """Validate report fields and securely store an optional photo.

    Returns (data, errors, final_image_filename, newly_saved_image_filename).
    """
    data = {
        "name": (form.get("name") or "").strip(),
        "category": (form.get("category") or "").strip(),
        "description": (form.get("description") or "").strip(),
        "color": (form.get("color") or "").strip(),
        "location": (form.get("location") or "").strip(),
        "event_date": (form.get("event_date") or "").strip(),
        "identifying_details": (form.get("identifying_details") or "").strip(),
    }
    errors: dict[str, str] = {}

    if not (2 <= len(data["name"]) <= 100):
        errors["name"] = "Item name must be between 2 and 100 characters."

    if data["category"] not in CATEGORIES:
        errors["category"] = "Please choose a category from the list."

    if not (10 <= len(data["description"]) <= 1500):
        errors["description"] = "Please describe the item using 10 to 1500 characters."

    if not (2 <= len(data["color"]) <= 40):
        errors["color"] = "Colour must be between 2 and 40 characters."

    if not (2 <= len(data["location"]) <= 120):
        errors["location"] = "Location must be between 2 and 120 characters."

    if not data["event_date"]:
        errors["event_date"] = "Please select the date."
    else:
        try:
            event_date = date.fromisoformat(data["event_date"])
            today = date.today()
            if event_date > today:
                errors["event_date"] = "The date cannot be in the future."
            elif event_date < today - timedelta(days=365 * 5):
                errors["event_date"] = "Please enter a date within the last five years."
        except ValueError:
            errors["event_date"] = "Please enter a valid date."

    if len(data["identifying_details"]) > 1000:
        errors["identifying_details"] = "Additional details cannot exceed 1000 characters."

    new_image = None
    image_file = files.get("image") if files else None
    if image_file is not None and getattr(image_file, "filename", ""):
        if errors:
            # Validate text fields first so rejected forms never leave orphaned uploads.
            errors["image"] = "Please fix the other fields, then submit your photo again."
        else:
            try:
                new_image = save_item_image(image_file)
            except UploadError as exc:
                errors["image"] = str(exc)

    final_image = new_image if new_image else existing_image
    return data, errors, final_image, new_image
