"""Ownership claims, authorization, admin review workflow, notifications and item status."""

from __future__ import annotations

from conftest import ADMIN_EMAIL, ADMIN_PASSWORD, get_csrf, login, register_student, submit_item

from models.claim import Claim
from models.database import get_db
from models.item import Item


def _logout(client):
    token = get_csrf(client, "/notifications")
    return client.post("/logout", data={"_csrf_token": token}, follow_redirects=True)


def _register_second_student(client):
    _logout(client)
    return register_student(client, email="finder@test.mite", full_name="Rohan Kamath", student_id="4MT22CS052")


def _submit_claim(client, item_id, message, supporting_info="", lost_item_id=""):
    token = get_csrf(client, f"/items/{item_id}")
    return client.post(
        f"/items/{item_id}/claim",
        data={
            "_csrf_token": token,
            "message": message,
            "supporting_info": supporting_info,
            "lost_item_id": lost_item_id,
        },
        follow_redirects=True,
    )


def _setup_found_item(client):
    """Register owner-of-lost + finder; returns (found_item_id, lost_item_id)."""
    register_student(client)
    submit_item(client, "lost", name="Black wireless earbuds", color="Black", location="Central Library")
    with client.application.app_context():
        lost_id = Item.list_items({})[0][0]["id"]
    _register_second_student(client)
    submit_item(client, "found", name="Black wireless earbuds", color="Black", location="Central Library")
    with client.application.app_context():
        found_id = get_db().execute("SELECT id FROM items WHERE type = 'found'").fetchone()["id"]
    _logout(client)
    login(client, "ananya@test.mite", "Student@123")
    return found_id, lost_id


def test_claim_submission_updates_item_and_notifies(app, client):
    found_id, lost_id = _setup_found_item(client)
    page = client.get(f"/items/{found_id}").get_data(as_text=True)
    assert "Think this is yours?" in page
    assert "Secret private mark XYZ-999" not in page

    response = _submit_claim(
        client, found_id,
        "This is my earbuds set. The blue case has a white scuff on the lid and I lost it in the library on the same day.",
        supporting_info="I can bring the purchase bill and the box with the serial number.",
        lost_item_id=str(lost_id),
    )
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Pending review" in html
    assert "Awaiting administrator review" in html

    with app.app_context():
        db = get_db()
        claim = db.execute("SELECT * FROM claims").fetchone()
        assert claim["status"] == "pending"
        assert claim["item_id"] == found_id
        assert claim["lost_item_id"] == lost_id
        assert Item.get_by_id(found_id)["status"] == "pending_claim"

        # Finder + all admins were notified; the claimant sees a pending-claim card, not the form.
        finder_note = db.execute(
            "SELECT * FROM notifications WHERE user_id = (SELECT user_id FROM items WHERE id = ?) AND type = 'claim'",
            (found_id,),
        ).fetchone()
        assert finder_note is not None
        admin_note = db.execute(
            "SELECT n.* FROM notifications n JOIN users u ON u.id = n.user_id WHERE u.role = 'admin' AND n.type = 'claim'"
        ).fetchone()
        assert admin_note is not None
        assert f"/admin/claims/{claim['id']}" == admin_note["link"]

    detail = client.get(f"/items/{found_id}").get_data(as_text=True)
    assert "Your claim is being reviewed" in detail
    assert "Submit ownership claim" not in detail

    # Duplicate pending claim is blocked
    again = _submit_claim(client, found_id, "Trying to submit the same claim twice with enough characters in the message.")
    assert "already have a pending claim" in again.get_data(as_text=True)
    with app.app_context():
        assert Claim.stats()["pending"] == 1


def test_claim_validation_and_linking_rules(app, client):
    found_id, lost_id = _setup_found_item(client)

    short = _submit_claim(client, found_id, "too short")
    assert "15 to 1500 characters" in short.get_data(as_text=True)

    long_support = _submit_claim(
        client, found_id,
        "A properly detailed ownership explanation that is long enough to pass validation checks.",
        supporting_info="x" * 1001,
    )
    assert "cannot exceed 1000 characters" in long_support.get_data(as_text=True)

    # The finder cannot submit an ownership claim on the item they reported as found
    _logout(client)
    login(client, "finder@test.mite", "Student@123")
    long_support = _submit_claim(
        client, found_id,
        "I am the finder of this item and I am trying to claim my own found report with a long message.",
    )
    assert "cannot claim an item that you reported as found" in long_support.get_data(as_text=True)
    with app.app_context():
        assert Claim.stats()["total"] == 0


def test_claim_for_lost_item_is_rejected(app, client):
    found_id, lost_id = _setup_found_item(client)
    response = _submit_claim(client, lost_id, "This is a lost report, not a found one, so a claim should not be accepted.")
    assert "only be submitted for found items" in response.get_data(as_text=True)
    with app.app_context():
        assert Claim.stats()["total"] == 0


def test_only_claimant_and_admin_can_view_claim(app, client):
    found_id, _lost_id = _setup_found_item(client)
    _submit_claim(client, found_id, "This is my earbuds set with the blue charging case and a white scuff on the lid.")
    with app.app_context():
        claim_id = get_db().execute("SELECT id FROM claims").fetchone()["id"]

    assert client.get(f"/claims/{claim_id}").status_code == 200
    assert "My claims" in client.get("/claims").get_data(as_text=True)

    _logout(client)
    register_student(client, email="stranger@test.mite", full_name="Curious Stranger", student_id="4MT22CS404")
    assert client.get(f"/claims/{claim_id}").status_code == 403
    assert client.get(f"/admin/claims/{claim_id}").status_code == 403
    claims_page = client.get("/claims").get_data(as_text=True)
    assert "This is my earbuds set" not in claims_page

    _logout(client)
    login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    admin_view = client.get(f"/admin/claims/{claim_id}")
    assert admin_view.status_code == 200
    html = admin_view.get_data(as_text=True)
    assert "This is my earbuds set" in html
    assert "Secret private mark XYZ-999" in html
    assert "Approve &amp; mark returned" in html
    # Admin route /claims redirects to admin claims queue
    redirected = client.get("/claims")
    assert redirected.status_code == 302 and redirected.headers["Location"].endswith("/admin/claims")


def test_admin_approval_marks_returned_notifies_and_blocks_review(app, client):
    found_id, lost_id = _setup_found_item(client)
    _submit_claim(client, found_id, "This is my earbuds set with the blue charging case and a white scuff on the lid.", lost_item_id=str(lost_id))
    with app.app_context():
        claim_id = get_db().execute("SELECT id FROM claims").fetchone()["id"]

    _logout(client)
    login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    token = get_csrf(client, f"/admin/claims/{claim_id}")
    response = client.post(
        f"/admin/claims/{claim_id}/review",
        data={"_csrf_token": token, "decision": "approved", "admin_note": "Verified the scuffed blue case and the purchase bill."},
        follow_redirects=True,
    )
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Claim approved" in html
    assert "Approved" in html
    assert "Review completed" in html
    assert 'name="decision"' not in html

    with app.app_context():
        db = get_db()
        claim = db.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
        assert claim["status"] == "approved"
        assert claim["reviewed_by"] is not None
        assert claim["reviewed_at"] is not None
        assert claim["admin_note"].startswith("Verified the scuffed")
        assert Item.get_by_id(found_id)["status"] == "returned"
        assert Item.get_by_id(lost_id)["status"] == "returned"
        approved_note = db.execute(
            "SELECT * FROM notifications WHERE user_id = ? AND title = 'Ownership claim approved'", (claim["claimant_id"],)
        ).fetchone()
        assert approved_note is not None
        assert approved_note["link"] == f"/claims/{claim_id}"
        finder_note = db.execute(
            "SELECT * FROM notifications WHERE user_id = ? AND title = 'Reported item marked as returned'",
            (Item.get_by_id(found_id)["user_id"],),
        ).fetchone()
        assert finder_note is not None

    # A second review attempt is refused
    token = get_csrf(client, f"/admin/claims/{claim_id}")
    repeat = client.post(
        f"/admin/claims/{claim_id}/review",
        data={"_csrf_token": token, "decision": "rejected", "admin_note": "Trying to change a final decision."},
        follow_redirects=True,
    )
    assert "already been reviewed" in repeat.get_data(as_text=True)
    with app.app_context():
        assert get_db().execute("SELECT status FROM claims WHERE id = ?", (claim_id,)).fetchone()["status"] == "approved"

    # Claimant sees the approval, the note and the returned state
    _logout(client)
    login(client, "ananya@test.mite", "Student@123")
    claim_html = client.get(f"/claims/{claim_id}").get_data(as_text=True)
    assert "Verified the scuffed blue case" in claim_html
    assert "Item marked as returned" in claim_html
    item_html = client.get(f"/items/{found_id}").get_data(as_text=True)
    assert "This item has been returned" in item_html
    assert "Submit ownership claim" not in item_html
    inbox = client.get("/notifications").get_data(as_text=True)
    assert "Ownership claim approved" in inbox


def test_rejection_reopens_item_and_notifies_claimant(app, client):
    found_id, _lost_id = _setup_found_item(client)
    _submit_claim(client, found_id, "I think this is mine because I lost earbuds somewhere on campus last week.")
    with app.app_context():
        claim_id = get_db().execute("SELECT id FROM claims").fetchone()["id"]
        finder_id = Item.get_by_id(found_id)["user_id"]

    _logout(client)
    login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    token = get_csrf(client, f"/admin/claims/{claim_id}")
    response = client.post(
        f"/admin/claims/{claim_id}/review",
        data={"_csrf_token": token, "decision": "rejected", "admin_note": "Please provide the colour of the charging case or a photo."},
        follow_redirects=True,
    )
    assert "Claim rejected" in response.get_data(as_text=True)
    html = response.get_data(as_text=True)
    assert "Rejected" in html
    assert "Please provide the colour of the charging case" in html

    with app.app_context():
        db = get_db()
        assert db.execute("SELECT status FROM claims WHERE id = ?", (claim_id,)).fetchone()["status"] == "rejected"
        assert Item.get_by_id(found_id)["status"] == "open"
        rejected_note = db.execute(
            "SELECT * FROM notifications WHERE user_id = (SELECT claimant_id FROM claims WHERE id = ?) AND title = 'Ownership claim needs attention'",
            (claim_id,),
        ).fetchone()
        assert rejected_note is not None
        reopened_note = db.execute(
            "SELECT * FROM notifications WHERE user_id = ? AND title = 'Your found item is open again'", (finder_id,)
        ).fetchone()
        assert reopened_note is not None

    # The item can receive a new claim now, and the previous claim form is available again.
    _logout(client)
    login(client, "ananya@test.mite", "Student@123")
    assert "Think this is yours?" in client.get(f"/items/{found_id}").get_data(as_text=True)


def test_approval_auto_rejects_competing_pending_claims(app, client):
    register_student(client)
    submit_item(client, "lost", name="Black wireless earbuds", color="Black", location="Central Library")
    with client.application.app_context():
        lost_id = Item.list_items({})[0][0]["id"]

    _register_second_student(client)
    submit_item(client, "found", name="Black wireless earbuds", color="Black", location="Central Library")
    with client.application.app_context():
        found_id = get_db().execute("SELECT id FROM items WHERE type = 'found'").fetchone()["id"]

    # First claimant (Ananya) submits
    _logout(client)
    login(client, "ananya@test.mite", "Student@123")
    _submit_claim(client, found_id, "First claimant: this is my earbuds set with the blue charging case and a scuff.")

    # Second claimant (Sneha) submits on the same item
    _logout(client)
    register_student(client, email="sneha@test.mite", full_name="Sneha Rao", student_id="4MT23IS014")
    _submit_claim(client, found_id, "Second claimant: I also believe these black earbuds are mine because I lost them in the library.")
    with client.application.app_context():
        claims = get_db().execute("SELECT * FROM claims ORDER BY id").fetchall()
        assert len(claims) == 2 and all(c["status"] == "pending" for c in claims)
        first_claim_id, second_claim_id = claims[0]["id"], claims[1]["id"]

    _logout(client)
    login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    token = get_csrf(client, f"/admin/claims/{second_claim_id}")
    response = client.post(
        f"/admin/claims/{second_claim_id}/review",
        data={"_csrf_token": token, "decision": "approved", "admin_note": "Second claimant provided the receipt with the serial number."},
        follow_redirects=True,
    )
    assert "Claim approved" in response.get_data(as_text=True)

    with client.application.app_context():
        db = get_db()
        first = db.execute("SELECT * FROM claims WHERE id = ?", (first_claim_id,)).fetchone()
        second = db.execute("SELECT * FROM claims WHERE id = ?", (second_claim_id,)).fetchone()
        assert second["status"] == "approved"
        assert first["status"] == "rejected"
        assert "Another ownership claim was approved" in first["admin_note"]
        assert Item.get_by_id(found_id)["status"] == "returned"
        note = db.execute(
            "SELECT * FROM notifications WHERE user_id = ? AND title = 'Ownership claim could not be approved'",
            (first["claimant_id"],),
        ).fetchone()
        assert note is not None

    # Ananya sees the auto-rejection note
    _logout(client)
    login(client, "ananya@test.mite", "Student@123")
    html = client.get(f"/claims/{first_claim_id}").get_data(as_text=True)
    assert "Another ownership claim was approved" in html


def test_admin_cannot_approve_claim_for_unavailable_item(app, client):
    found_id, _lost_id = _setup_found_item(client)
    _submit_claim(client, found_id, "This is my earbuds set with the blue charging case and a white scuff on the lid.")
    with client.application.app_context():
        claim_id = get_db().execute("SELECT id FROM claims").fetchone()["id"]

    _logout(client)
    login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    token = get_csrf(client, f"/admin/claims/{claim_id}")
    client.post(
        f"/admin/items/{found_id}/status",
        data={"_csrf_token": token, "status": "archived"},
        follow_redirects=True,
    )
    detail = client.get(f"/admin/claims/{claim_id}").get_data(as_text=True)
    assert "cannot be approved" in detail
    assert "disabled" in detail
    response = client.post(
        f"/admin/claims/{claim_id}/review",
        data={"_csrf_token": token, "decision": "approved", "admin_note": "Trying to approve an archived item"},
        follow_redirects=True,
    )
    assert "cannot be approved" in response.get_data(as_text=True)
    with client.application.app_context():
        assert get_db().execute("SELECT status FROM claims WHERE id = ?", (claim_id,)).fetchone()["status"] == "pending"
