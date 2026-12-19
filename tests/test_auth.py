"""Authentication, session management, CSRF and role-based access control."""

from __future__ import annotations

from conftest import ADMIN_EMAIL, ADMIN_PASSWORD, STUDENT_PASSWORD, get_csrf, login, logout, register_student

from models.user import User


def test_public_landing_and_health(client):
    response = client.get("/")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "mite_logo.png" in html
    assert "MITE" in html
    assert client.get("/health").get_json() == {"status": "ok"}


def test_student_registration_creates_hashed_account_and_logs_in(app, client):
    response = register_student(client)
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Student dashboard" in html

    with app.app_context():
        user = User.get_by_email("ananya@test.mite")
        assert user is not None
        assert user["role"] == "student"
        assert user["password_hash"] != STUDENT_PASSWORD
        assert STUDENT_PASSWORD not in user["password_hash"]


def test_registration_validation_rejects_bad_input_and_duplicates(app, client):
    token = get_csrf(client, "/register")
    response = client.post(
        "/register",
        data={
            "_csrf_token": token,
            "full_name": "A",
            "email": "not-an-email",
            "student_id": "x",
            "department": "Unknown Department",
            "phone": "abc",
            "password": "weak",
            "confirm_password": "different",
        },
    )
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Enter a valid email address." in html
    assert "Password must be at least 8 characters long." in html
    assert "The two passwords do not match." in html

    with app.app_context():
        assert User.get_by_email("not-an-email") is None

    register_student(client)
    logout(client)
    duplicate = register_student(client, email="ananya@test.mite", student_id="4MT22CS001")
    assert "An account with this email already exists" in duplicate.get_data(as_text=True)


def test_admin_email_cannot_be_registered_as_student(app, client):
    response = register_student(client, email=ADMIN_EMAIL, student_id="4MT22CS999")
    assert "An account with this email already exists" in response.get_data(as_text=True)


def test_login_logout_and_generic_error_message(app, client):
    register_student(client)
    logout(client)

    bad = login(client, "ananya@test.mite", "WrongPassword1")
    assert "Incorrect email or password" in bad.get_data(as_text=True)

    unknown = login(client, "nobody@test.mite", "Whatever#123")
    assert "Incorrect email or password" in unknown.get_data(as_text=True)

    good = login(client, "ananya@test.mite", STUDENT_PASSWORD)
    assert good.status_code == 200
    assert "Student dashboard" in good.get_data(as_text=True)

    out = logout(client)
    assert "signed out" in out.get_data(as_text=True)
    protected = client.get("/dashboard", follow_redirects=True)
    assert "Sign in to your account" in protected.get_data(as_text=True)


def test_csrf_protection_blocks_post_without_token(app, client):
    register_student(client)
    response = client.post("/report/lost", data={"name": "No token"})
    assert response.status_code == 400
    assert "Invalid request" in response.get_data(as_text=True)

    client.post("/logout", data={"_csrf_token": get_csrf(client, "/notifications")}, follow_redirects=True)
    response = client.post("/login", data={"email": "ananya@test.mite", "password": STUDENT_PASSWORD})
    assert response.status_code == 400


def test_student_cannot_access_admin_area(client):
    register_student(client)
    response = client.get("/admin")
    assert response.status_code == 403
    response = client.get("/admin/users")
    assert response.status_code == 403
    response = client.get("/admin/claims")
    assert response.status_code == 403
    response = client.post("/admin/users/1/toggle", data={"_csrf_token": get_csrf(client, "/notifications")})
    assert response.status_code == 403


def test_admin_login_and_dashboard_access(client):
    response = login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Operations overview" in html
    for path in ("/admin/items", "/admin/claims", "/admin/users", "/admin/activity"):
        assert client.get(path).status_code == 200


def test_deactivated_user_is_signed_out_and_blocked(app, client):
    register_student(client)
    with app.app_context():
        user = User.get_by_email("ananya@test.mite")
        User.set_active(user["id"], False)
    response = client.get("/dashboard", follow_redirects=True)
    html = response.get_data(as_text=True)
    assert "deactivated" in html.lower()
    assert "Sign in to your account" in html

    attempt = login(client, "ananya@test.mite", STUDENT_PASSWORD)
    assert "deactivated" in attempt.get_data(as_text=True).lower()


def test_open_redirect_is_ignored_on_login(client):
    token = get_csrf(client, "/login")
    response = client.post(
        "/login?next=//evil.example.com",
        data={"_csrf_token": token, "email": ADMIN_EMAIL, "password": ADMIN_PASSWORD, "next": "//evil.example.com"},
    )
    assert response.status_code == 302
    location = response.headers["Location"]
    assert "evil.example.com" not in location
    assert location.endswith("/admin")
