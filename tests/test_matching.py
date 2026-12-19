"""AI-based matching: TF-IDF + cosine similarity behaviour, thresholds and notifications."""

from __future__ import annotations

from conftest import get_csrf, login, register_student, submit_item

from models.database import get_db
from models.item import Item
from services.matching import compute_matches, find_matches


def _login_as_new_student(client, email, name, student_id):
    client.post("/logout", data={"_csrf_token": get_csrf(client, "/notifications")}, follow_redirects=True)
    register_student(client, email=email, full_name=name, student_id=student_id)


def test_similar_reports_produce_high_score_and_notifications(app, client):
    register_student(client)
    submit_item(
        client, "lost", name="Black wireless earbuds", category="Electronics", color="Black", location="Central Library",
        description="Lost my black wireless earbuds inside a blue charging case at the Central Library reading table yesterday.",
    )
    _login_as_new_student(client, "finder@test.mite", "Rohan Kamath", "4MT22CS052")
    response = submit_item(
        client, "found", name="Black wireless earbuds with blue case", category="Electronics", color="Black", location="Central Library",
        description="Found black wireless earbuds inside a blue charging case on a reading table in the Central Library.",
    )
    assert response.status_code == 200
    # The finder is taken to the matches page because a strong match exists.
    html = response.get_data(as_text=True)
    assert "Potential matches" in html
    assert "% similar" in html

    with app.app_context():
        db = get_db()
        lost = db.execute("SELECT * FROM items WHERE type = 'lost'").fetchone()
        found = db.execute("SELECT * FROM items WHERE type = 'found'").fetchone()
        matches = find_matches(lost)
        assert matches, "Expected at least one potential match"
        assert matches[0]["item"]["id"] == found["id"]
        assert matches[0]["percent"] >= 40
        assert any(signal["key"] == "category" and signal["matched"] for signal in matches[0]["signals"])
        assert any(signal["key"] == "colour" and signal["matched"] for signal in matches[0]["signals"])
        assert any(signal["key"] == "location" and signal["matched"] for signal in matches[0]["signals"])

        # Both students were notified about the potential match.
        lost_owner_id = lost["user_id"]
        found_owner_id = found["user_id"]
        for user_id in (lost_owner_id, found_owner_id):
            note = db.execute(
                "SELECT * FROM notifications WHERE user_id = ? AND type = 'match'", (user_id,)
            ).fetchone()
            assert note is not None
            assert "does not confirm ownership" in note["message"]
            assert "/items/" in note["link"]

        alerts = db.execute("SELECT * FROM match_alerts").fetchall()
        assert len(alerts) == 2


def test_unrelated_reports_do_not_match(app, client):
    register_student(client)
    submit_item(
        client, "lost", name="Black wireless earbuds", category="Electronics", color="Black", location="Central Library",
        description="Lost black wireless earbuds in a blue charging case at the library reading table.",
    )
    _login_as_new_student(client, "other@test.mite", "Meera Nair", "4MT23AI009")
    response = submit_item(
        client, "found", name="Yellow umbrella", category="Umbrella", color="Yellow", location="Sports Ground",
        description="Bright yellow foldable umbrella with a curved black handle, found beside the basketball court.",
    )
    html = response.get_data(as_text=True)
    assert "No strong potential matches yet" in html
    with app.app_context():
        lost = get_db().execute("SELECT * FROM items WHERE type = 'lost'").fetchone()
        found = get_db().execute("SELECT * FROM items WHERE type = 'found'").fetchone()
        assert compute_matches(lost, [found]) == []
        assert find_matches(lost) == []
        assert get_db().execute("SELECT COUNT(*) AS c FROM match_alerts").fetchone()["c"] == 0


def test_matching_ignores_private_details_and_same_user_reports(app, client):
    register_student(client)
    submit_item(
        client, "lost", name="Blue backpack", category="Bags & Backpacks", color="Blue", location="Canteen",
        description="Navy blue laptop backpack left on a chair in the canteen during lunch break.",
        identifying_details="secret-owner-word",
    )
    # Same student reports a found item with matching words: must never match their own report.
    submit_item(
        client, "found", name="Blue backpack", category="Bags & Backpacks", color="Blue", location="Canteen",
        description="Navy blue laptop backpack found on a chair in the canteen during lunch break.",
        identifying_details="secret-owner-word",
    )
    with app.app_context():
        lost = get_db().execute("SELECT * FROM items WHERE type = 'lost'").fetchone()
        found = get_db().execute("SELECT * FROM items WHERE type = 'found'").fetchone()
        assert find_matches(lost) == []
        assert find_matches(found) == []

        # Private details must not influence the score at all.
        from services.matching import _weighted_document

        assert "secret-owner-word" not in _weighted_document(lost)
        assert "private-cue" not in _weighted_document(found)


def test_matches_page_shows_leads_and_never_claims_ownership(app, client):
    register_student(client)
    submit_item(client, "lost", name="Black wireless earbuds")
    html = client.get("/matches").get_data(as_text=True)
    assert "No potential matches right now" in html
    assert "not proof of ownership" in html.lower()

    _login_as_new_student(client, "finder@test.mite", "Rohan Kamath", "4MT22CS052")
    submit_item(client, "found", name="Black wireless earbuds", color="Black", location="Central Library")
    html = client.get("/matches").get_data(as_text=True)
    assert "Black wireless earbuds" in html
    assert "% similar" in html
    assert "View full report" in html
    assert "not proof of ownership" in html.lower()
    assert "Similarity suggests a lead only" in html or "A similarity score is a lead" in html


def test_notifications_page_marks_read(app, client):
    register_student(client)
    submit_item(client, "lost", name="Black wireless earbuds")
    _login_as_new_student(client, "finder@test.mite", "Rohan Kamath", "4MT22CS052")
    submit_item(client, "found", name="Black wireless earbuds", color="Black", location="Central Library")
    html = client.get("/notifications").get_data(as_text=True)
    assert "Potential match found" in html
    token = get_csrf(client, "/notifications")
    opened = client.get("/notifications/1/open", follow_redirects=True)
    assert opened.status_code == 200
    after = client.get("/notifications").get_data(as_text=True)
    assert "0</strong> unread" in after
    # Another user cannot open somebody else's notification
    _login_as_new_student(client, "third@test.mite", "Sneha Rao", "4MT23IS014")
    assert client.get("/notifications/1/open").status_code == 404
    fresh_token = get_csrf(client, "/notifications")
    done = client.post("/notifications/read-all", data={"_csrf_token": fresh_token}, follow_redirects=True)
    assert done.status_code == 200
    assert "caught up" in done.get_data(as_text=True)
