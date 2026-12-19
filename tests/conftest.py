"""Pytest fixtures: isolated app instance, temporary database, upload folder and helpers."""

from __future__ import annotations

import re
import sys
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402

ADMIN_EMAIL = "admin@test.mite"
ADMIN_PASSWORD = "AdminPass#2026"
STUDENT_PASSWORD = "Student@123"


@pytest.fixture()
def app(tmp_path):
    application = create_app(
        {
            "TESTING": True,
            "DATABASE": str(tmp_path / "test.db"),
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "SECRET_KEY": "test-secret-key-for-session-signing",
            "ADMIN_EMAIL": ADMIN_EMAIL,
            "ADMIN_PASSWORD": ADMIN_PASSWORD,
            "ADMIN_NAME": "Test Administrator",
            "CSRF_ENABLED": True,
            "MAX_IMAGE_SIZE": 5 * 1024 * 1024,
            "MAX_CONTENT_LENGTH": 8 * 1024 * 1024,
        }
    )
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def runner(app):
    return app.test_cli_runner()


def csrf_from(html: str) -> str:
    match = re.search(r'name="_csrf_token"\s+value="([^"]+)"', html)
    assert match, "CSRF token not found in page"
    return match.group(1)


def get_csrf(client, url: str = "/login") -> str:
    response = client.get(url)
    assert response.status_code == 200
    return csrf_from(response.get_data(as_text=True))


def register_student(client, email="ananya@test.mite", full_name="Ananya Shetty", student_id="4MT22CS001", password=STUDENT_PASSWORD, phone=""):
    token = get_csrf(client, "/register")
    return client.post(
        "/register",
        data={
            "_csrf_token": token,
            "full_name": full_name,
            "email": email,
            "student_id": student_id,
            "department": "Computer Science & Engineering",
            "phone": phone,
            "password": password,
            "confirm_password": password,
            "terms": "1",
        },
        follow_redirects=True,
    )


def login(client, email, password):
    token = get_csrf(client, "/login")
    return client.post(
        "/login",
        data={"_csrf_token": token, "email": email, "password": password},
        follow_redirects=True,
    )


def logout(client):
    token = get_csrf(client, "/notifications")
    return client.post("/logout", data={"_csrf_token": token}, follow_redirects=True)


def make_image_bytes(fmt="PNG", size=(320, 240), color=(30, 110, 200)) -> bytes:
    buffer = BytesIO()
    image = Image.new("RGB", size, color)
    image.save(buffer, format=fmt)
    return buffer.getvalue()


def item_form_data(**overrides):
    today = date.today()
    data = {
        "name": "Black wireless earbuds",
        "category": "Electronics",
        "description": "Black wireless earbuds inside a matte blue charging case with a small scuff on the lid, left in the library.",
        "color": "Black",
        "location": "Central Library",
        "event_date": (today - timedelta(days=1)).isoformat(),
        "identifying_details": "Secret private mark XYZ-999",
    }
    data.update(overrides)
    return data


def submit_item(client, item_type: str, **overrides):
    page = client.get(f"/report/{item_type}")
    token = csrf_from(page.get_data(as_text=True))
    overrides = dict(overrides)
    image = overrides.pop("image_bytes", None)
    image_name = overrides.pop("image_name", "photo.png")
    image_content_type = overrides.pop("image_content_type", "image/png")
    data = item_form_data(**overrides)
    data["_csrf_token"] = token
    if image:
        data["image"] = (BytesIO(image), image_name, image_content_type)
    return client.post(f"/report/{item_type}", data=data, content_type="multipart/form-data", follow_redirects=True)
