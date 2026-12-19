"""Reporting, validation, secure uploads, browsing and search."""

from __future__ import annotations

from datetime import date, timedelta

from conftest import get_csrf, login, make_image_bytes, register_student, submit_item

from models.item import Item


def test_report_lost_and_found_items(app, client):
    register_student(client)
    lost = submit_item(client, "lost")
    assert lost.status_code == 200
    assert "Black wireless earbuds" in lost.get_data(as_text=True)
    assert "Lost item" in lost.get_data(as_text=True)

    found = submit_item(
        client,
        "found",
        name="Blue backpack with yellow keychain",
        category="Bags & Backpacks",
        description="Navy blue backpack with a yellow star keychain, found on a chair in the canteen near the billing counter.",
        color="Blue",
        location="Canteen",
    )
    assert found.status_code == 200
    html = found.get_data(as_text=True)
    assert "Blue backpack with yellow keychain" in html
    assert "Found item" in html

    with app.app_context():
        items, total = Item.list_items({})
        assert total == 2
        types = sorted(item["type"] for item in items)
        assert types == ["found", "lost"]


def test_report_validation_errors_are_shown_and_nothing_saved(app, client):
    register_student(client)
    token = get_csrf(client, "/report/lost")
    response = client.post(
        "/report/lost",
        data={
            "_csrf_token": token,
            "name": "X",
            "category": "Not a real category",
            "description": "too short",
            "color": "",
            "location": "",
            "event_date": (date.today() + timedelta(days=3)).isoformat(),
            "identifying_details": "y" * 1001,
            "type": "admin",
            "status": "returned",
            "user_id": "1",
        },
    )
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Item name must be between 2 and 100 characters." in html
    assert "Please choose a category from the list." in html
    assert "Please describe the item using 10 to 1500 characters." in html
    assert "Colour must be between 2 and 40 characters." in html
    assert "Location must be between 2 and 120 characters." in html
    assert "The date cannot be in the future." in html
    assert "Additional details cannot exceed 1000 characters." in html
    with app.app_context():
        assert Item.list_items({})[1] == 0


def test_valid_image_upload_is_reencoded_with_random_name(app, client, tmp_path):
    register_student(client)
    response = submit_item(client, "found", image_bytes=make_image_bytes("PNG"), image_name="my photo.png")
    assert response.status_code == 200
    with app.app_context():
        item = Item.list_items({})[0][0]
        filename = item["image_filename"]
        assert filename and filename.endswith(".png")
        assert filename != "my photo.png"
        assert len(filename.split(".")[0]) == 32
        saved = tmp_path / "uploads" / filename
        assert saved.exists()
        assert saved.stat().st_size > 0
    html = client.get(f"/items/{item['id']}").get_data(as_text=True)
    assert f"/static/uploads/{filename}" in html


def test_fake_image_and_bad_extension_and_oversize_are_rejected(app, client, tmp_path):
    register_student(client)
    # Valid extension but not an image
    response = submit_item(client, "lost", image_bytes=b"this is definitely not an image", image_name="fake.png")
    html = response.get_data(as_text=True)
    assert "We could not read that image" in html

    # Disallowed extension
    response = submit_item(client, "lost", image_bytes=b"<svg xmlns='http://www.w3.org/2000/svg'></svg>", image_name="vector.svg")
    assert "Unsupported image type" in response.get_data(as_text=True)

    # Oversize payload (more than the configured limit, below the whole-request limit)
    big = b"\x89PNG\r\n\x1a\n" + b"0" * (5 * 1024 * 1024 + 10)
    response = submit_item(client, "lost", image_bytes=big, image_name="huge.png")
    assert "larger than 5 MB" in response.get_data(as_text=True)

    with app.app_context():
        assert Item.list_items({})[1] == 0
    uploads = tmp_path / "uploads"
    assert not uploads.exists() or not any(uploads.iterdir())


def test_private_identifying_details_only_visible_to_owner_and_admin(app, client):
    register_student(client)
    submit_item(client, "lost", identifying_details="PRIVATE-CUE-4711")
    with app.app_context():
        item_id = Item.list_items({})[0][0]["id"]

    owner_html = client.get(f"/items/{item_id}").get_data(as_text=True)
    assert "PRIVATE-CUE-4711" in owner_html

    # Another student cannot see the private details
    client.post("/logout", data={"_csrf_token": get_csrf(client, "/notifications")})
    register_student(client, email="other@test.mite", full_name="Other Student", student_id="4MT22CS777")
    other_html = client.get(f"/items/{item_id}").get_data(as_text=True)
    assert "PRIVATE-CUE-4711" not in other_html
    assert "Some details are kept private" in other_html

    client.post("/logout", data={"_csrf_token": get_csrf(client, "/notifications")})
    login(client, "admin@test.mite", "AdminPass#2026")
    admin_html = client.get(f"/items/{item_id}").get_data(as_text=True)
    assert "PRIVATE-CUE-4711" in admin_html


def test_browse_search_and_filters(app, client):
    register_student(client)
    submit_item(client, "lost", name="Black wireless earbuds", category="Electronics", color="Black", location="Central Library")
    submit_item(
        client, "found", name="Silver water bottle", category="Water Bottles", color="Silver", location="Canteen",
        description="Silver stainless steel water bottle with a black screw cap, found on a canteen table after lunch.",
    )
    submit_item(
        client, "lost", name="Brown leather wallet", category="Wallet & Purse", color="Brown", location="Central Library",
        description="Brown bi-fold leather wallet with a library card inside, lost in the library reading hall.",
    )

    def names(query: str) -> str:
        response = client.get(f"/browse?{query}")
        assert response.status_code == 200
        return response.get_data(as_text=True)

    html = names("")
    assert "Black wireless earbuds" in html and "Silver water bottle" in html and "Brown leather wallet" in html

    html = names("q=water+bottle")
    assert "Silver water bottle" in html and "Brown leather wallet" not in html

    html = names("type=lost")
    assert "Black wireless earbuds" in html and "Brown leather wallet" in html and "Silver water bottle" not in html

    html = names("category=Wallet+%26+Purse")
    assert "Brown leather wallet" in html and "Silver water bottle" not in html

    html = names("location=Central+Library&type=lost&q=wallet")
    assert "Brown leather wallet" in html and "Black wireless earbuds" not in html

    yesterday = (date.today() - timedelta(days=1)).isoformat()
    html = names(f"date_from={yesterday}&date_to={yesterday}")
    assert "Brown leather wallet" in html
    html = names("date_from=2020-01-01&date_to=2020-01-02")
    assert "No matching items found" in html

    # SQL-injection style input is treated as plain text, never as SQL
    html = names("q=%27+OR+1%3D1+--")
    assert "No matching items found" in html

    # Unknown filter values are ignored safely
    html = names("category=Bogus&type=invalid&sort=1;DROP+TABLE+items")
    assert "Black wireless earbuds" in html and "Silver water bottle" in html


def test_browse_requires_login(client):
    response = client.get("/browse")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_unknown_item_returns_404(client):
    register_student(client)
    assert client.get("/items/9999").status_code == 404
    assert client.get("/report/unknown").status_code == 404
