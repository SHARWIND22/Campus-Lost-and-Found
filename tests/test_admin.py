"""Admin item management, user management and activity log."""

from __future__ import annotations

from conftest import ADMIN_EMAIL, ADMIN_PASSWORD, get_csrf, login, register_student, submit_item

from models.database import get_db
from models.item import Item
from models.user import User


def _admin_login(client):
    return login(client, ADMIN_EMAIL, ADMIN_PASSWORD)


def test_admin_edit_item_updates_and_notifies_reporter(app, client):
    register_student(client)
    submit_item(client, "lost", name="Black wireless earbuds")
    with app.app_context():
        item_id = Item.list_items({})[0][0]["id"]
        student_id = User.get_by_email("ananya@test.mite")["id"]
    client.post("/logout", data={"_csrf_token": get_csrf(client, "/notifications")}, follow_redirects=True)
    _admin_login(client)

    edit_page = client.get(f"/admin/items/{item_id}/edit")
    assert edit_page.status_code == 200
    assert "Edit item report" in edit_page.get_data(as_text=True)

    token = get_csrf(client, f"/admin/items/{item_id}/edit")
    response = client.post(
        f"/admin/items/{item_id}/edit",
        data={
            "_csrf_token": token,
            "name": "Black wireless earbuds (corrected)",
            "category": "Electronics",
            "description": "Corrected description: black wireless earbuds in a blue charging case, lost near the library entrance.",
            "color": "Black",
            "location": "Main Block",
            "event_date": "2026-01-05",
            "identifying_details": "Case has a white sticker.",
            "return_to": f"/admin/items/{item_id}/edit",
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert response.status_code == 200
    with app.app_context():
        item = Item.get_by_id(item_id)
        assert item["name"] == "Black wireless earbuds (corrected)"
        assert item["location"] == "Main Block"
        assert item["type"] == "lost"  # type never changes on edit
        note = get_db().execute(
            "SELECT * FROM notifications WHERE user_id = ? AND title = 'Your report was updated'", (student_id,)
        ).fetchone()
        assert note is not None
        assert note["link"] == f"/items/{item_id}"


def test_admin_edit_validation_keeps_original_values(app, client):
    register_student(client)
    submit_item(client, "found", name="Silver water bottle", category="Water Bottles")
    with app.app_context():
        item_id = Item.list_items({})[0][0]["id"]
    client.post("/logout", data={"_csrf_token": get_csrf(client, "/notifications")}, follow_redirects=True)
    _admin_login(client)
    token = get_csrf(client, f"/admin/items/{item_id}/edit")
    response = client.post(
        f"/admin/items/{item_id}/edit",
        data={"_csrf_token": token, "name": "", "category": "Bogus", "description": "short", "color": "", "location": "", "event_date": ""},
        content_type="multipart/form-data",
    )
    assert response.status_code == 200
    assert "Item name must be between 2 and 100 characters." in response.get_data(as_text=True)
    with app.app_context():
        item = Item.get_by_id(item_id)
        assert item["name"] == "Silver water bottle"
        assert item["category"] == "Water Bottles"


def test_admin_status_updates_and_delete(app, client, tmp_path):
    register_student(client)
    submit_item(client, "found", name="Silver water bottle")
    with app.app_context():
        item_id = Item.list_items({})[0][0]["id"]
        student_id = User.get_by_email("ananya@test.mite")["id"]
    client.post("/logout", data={"_csrf_token": get_csrf(client, "/notifications")}, follow_redirects=True)
    _admin_login(client)
    token = get_csrf(client, "/admin/items")

    for status, expected in (("pending_claim", "pending_claim"), ("returned", "returned"), ("archived", "archived"), ("open", "open")):
        response = client.post(
            f"/admin/items/{item_id}/status",
            data={"_csrf_token": token, "status": status, "next": "/admin/items"},
            follow_redirects=True,
        )
        assert response.status_code == 200
        with app.app_context():
            assert Item.get_by_id(item_id)["status"] == expected
            note = get_db().execute(
                "SELECT * FROM notifications WHERE user_id = ? AND title = 'Report status updated' ORDER BY id DESC", (student_id,)
            ).fetchone()
            assert note is not None

    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) AS c FROM notifications WHERE user_id = ? AND type = 'status'", (student_id,)).fetchone()["c"] == 4

    # Invalid status rejected
    bad = client.post(f"/admin/items/{item_id}/status", data={"_csrf_token": token, "status": "hacked"})
    assert bad.status_code == 400

    # Delete removes item and its claims
    response = client.post(f"/admin/items/{item_id}/delete", data={"_csrf_token": token, "next": "/admin/items"}, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        assert Item.get_by_id(item_id) is None


def test_admin_items_listing_and_filters(app, client):
    register_student(client)
    submit_item(client, "lost", name="Black wireless earbuds", category="Electronics")
    submit_item(client, "found", name="Silver water bottle", category="Water Bottles")
    client.post("/logout", data={"_csrf_token": get_csrf(client, "/notifications")}, follow_redirects=True)
    _admin_login(client)

    html = client.get("/admin/items").get_data(as_text=True)
    assert "Black wireless earbuds" in html and "Silver water bottle" in html
    html = client.get("/admin/items?type=found").get_data(as_text=True)
    assert "Silver water bottle" in html and "Black wireless earbuds" not in html
    html = client.get("/admin/items?category=Electronics&q=earbuds").get_data(as_text=True)
    assert "Black wireless earbuds" in html and "Silver water bottle" not in html
    html = client.get("/admin/items?q=zzzz").get_data(as_text=True)
    assert "No reports match those filters" in html


def test_admin_user_management_rules(app, client):
    register_student(client, email="student1@test.mite", full_name="Student One", student_id="4MT22CS101")
    client.post("/logout", data={"_csrf_token": get_csrf(client, "/notifications")}, follow_redirects=True)
    _admin_login(client)

    with app.app_context():
        student = User.get_by_email("student1@test.mite")
        admin = User.get_by_email(ADMIN_EMAIL)
        student_id, admin_id = student["id"], admin["id"]

    token = get_csrf(client, "/admin/users")
    html = client.get("/admin/users").get_data(as_text=True)
    assert "Student One" in html and "4MT22CS101" in html

    # Search & filters
    assert "Student One" not in client.get("/admin/users?q=nobody").get_data(as_text=True)
    assert "Student One" in client.get("/admin/users?role=student&status=active").get_data(as_text=True)

    # Deactivate
    response = client.post(f"/admin/users/{student_id}/toggle", data={"_csrf_token": token, "next": "/admin/users"}, follow_redirects=True)
    assert "deactivated" in response.get_data(as_text=True).lower()
    with app.app_context():
        assert User.get_by_id(student_id)["is_active"] == 0

    # Reactivate
    client.post(f"/admin/users/{student_id}/toggle", data={"_csrf_token": token, "next": "/admin/users"}, follow_redirects=True)
    with app.app_context():
        assert User.get_by_id(student_id)["is_active"] == 1

    # Self-deactivation is blocked
    response = client.post(f"/admin/users/{admin_id}/toggle", data={"_csrf_token": token, "next": "/admin/users"}, follow_redirects=True)
    assert "cannot deactivate your own" in response.get_data(as_text=True).lower()
    with app.app_context():
        assert User.get_by_id(admin_id)["is_active"] == 1

    # Self role change is blocked
    response = client.post(f"/admin/users/{admin_id}/role", data={"_csrf_token": token, "role": "student", "next": "/admin/users"}, follow_redirects=True)
    assert "cannot change your own role" in response.get_data(as_text=True).lower()
    with app.app_context():
        assert User.get_by_id(admin_id)["role"] == "admin"

    # Promote & demote another user
    response = client.post(f"/admin/users/{student_id}/role", data={"_csrf_token": token, "role": "admin", "next": "/admin/users"}, follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        assert User.get_by_id(student_id)["role"] == "admin"
    response = client.post(f"/admin/users/{student_id}/role", data={"_csrf_token": token, "role": "student", "next": "/admin/users"}, follow_redirects=True)
    with app.app_context():
        assert User.get_by_id(student_id)["role"] == "student"

    # Invalid role
    assert client.post(f"/admin/users/{student_id}/role", data={"_csrf_token": token, "role": "superuser"}).status_code == 400

    # Activity log records the actions and paginates
    html = client.get("/admin/activity").get_data(as_text=True)
    assert "Deactivated user account" in html
    assert "Changed account role to admin" in html
    assert client.get("/admin/activity?page=999").status_code == 200


def test_admin_dashboard_contains_real_statistics_and_charts(app, client):
    register_student(client)
    submit_item(client, "lost", name="Black wireless earbuds")
    submit_item(client, "found", name="Silver water bottle", category="Water Bottles")
    client.post("/logout", data={"_csrf_token": get_csrf(client, "/notifications")}, follow_redirects=True)
    _admin_login(client)

    html = client.get("/admin").get_data(as_text=True)
    assert "Operations overview" in html
    assert 'id="reportsChart"' in html
    assert 'id="categoriesChart"' in html
    assert 'id="claimsChart"' not in html  # no claims exist yet, so the empty state is shown instead
    assert '"Electronics"' in html and '"Water Bottles"' in html
    # One registered student, one lost item and one found item are counted from the database.
    assert html.count('data-counter="1"') >= 3
    assert 'data-counter="0"' in html  # no pending/approved claims or returned items yet
    assert "chart.umd.min.js" in html
    assert client.get("/admin/activity?page=1").status_code == 200


def test_ajax_style_requests_without_csrf_are_blocked_on_admin_post(client):
    _admin_login(client)
    response = client.post("/admin/items/1/status", data={"status": "archived"})
    assert response.status_code == 400
