"""Seed the database with realistic demo data for evaluation and screenshots.

Usage:
    .venv\\Scripts\\python.exe seed.py            # only seeds when the database has no items
    .venv\\Scripts\\python.exe seed.py --reset    # wipes users/items/claims/notifications and re-seeds

All seeded rows are stored as real records in SQLite, so every dashboard figure,
chart, match, claim and notification is computed from the database.
"""

from __future__ import annotations

import random
import sys
from datetime import date, datetime, timedelta

from werkzeug.security import generate_password_hash

from app import app
from models.claim import Claim
from models.database import get_db
from models.item import Item
from models.user import User
from services.activity import log_activity
from services.matching import process_new_item_matches

RNG = random.Random(20261219)

STUDENTS = [
    ("Ananya Shetty", "ananya.shetty@mite.edu.in", "4MT22CS018", "Computer Science & Engineering", "9845012345"),
    ("Rohan Kamath", "rohan.kamath@mite.edu.in", "4MT22CS052", "Computer Science & Engineering", "9845023456"),
    ("Sneha Rao", "sneha.rao@mite.edu.in", "4MT23IS014", "Information Science & Engineering", "9845034567"),
    ("Arjun Poojary", "arjun.poojary@mite.edu.in", "4MT22EC031", "Electronics & Communication Engineering", "9845045678"),
    ("Meera Nair", "meera.nair@mite.edu.in", "4MT23AI009", "Artificial Intelligence & Machine Learning", "9845056789"),
    ("Kiran Bhat", "kiran.bhat@mite.edu.in", "4MT21ME027", "Mechanical Engineering", "9845067890"),
    ("Diya Hegde", "diya.hegde@mite.edu.in", "4MT22CS071", "Computer Science & Engineering", "9845078901"),
    ("Nikhil Shenoy", "nikhil.shenoy@mite.edu.in", "4MT23EC045", "Electronics & Communication Engineering", "9845089012"),
]
STUDENT_PASSWORD = "Student@123"


def _timestamp(days_ago: int, hour: int = 10, minute: int = 15) -> str:
    moment = datetime.combine(date.today() - timedelta(days=days_ago), datetime.min.time()).replace(hour=hour, minute=minute)
    if moment > datetime.now():
        moment = datetime.now() - timedelta(minutes=RNG.randint(20, 90))
    return moment.strftime("%Y-%m-%d %H:%M:%S")


def _wipe() -> None:
    db = get_db()
    for table in ("match_alerts", "notifications", "activity_logs", "claims", "items", "users"):
        db.execute(f"DELETE FROM {table}")
    db.execute("DELETE FROM sqlite_sequence")
    db.commit()


def seed(reset: bool = False) -> dict:
    with app.app_context():
        db = get_db()
        admin = User.get_by_email(app.config["ADMIN_EMAIL"])
        existing_items = db.execute("SELECT COUNT(*) AS total FROM items").fetchone()["total"]
        if existing_items and not reset:
            print(f"Database already has {existing_items} items. Use --reset to rebuild demo data.")
            return {"skipped": True}

        if reset:
            _wipe()
            from models.database import init_db

            init_db()
            admin = User.get_by_email(app.config["ADMIN_EMAIL"])

        if admin is None:
            raise RuntimeError("Administrator account missing. Check ADMIN_EMAIL / ADMIN_PASSWORD in .env.")

        password_hash = generate_password_hash(STUDENT_PASSWORD)
        students: dict[str, int] = {}
        for index, (name, email, student_id, department, phone) in enumerate(STUDENTS):
            existing = User.get_by_email(email)
            if existing:
                students[email] = int(existing["id"])
                continue
            user_id = User.create(
                full_name=name,
                email=email,
                password_hash=password_hash,
                student_id=student_id,
                department=department,
                phone=phone,
            )
            students[email] = user_id
            log_activity(user_id, "Registered a new student account", "user", user_id, f"{name} ({student_id})", commit=False)
            db.execute("UPDATE users SET created_at = ? WHERE id = ?", (_timestamp(26 - index * 2, 9, 30 + index), user_id))

        def user(email_key: str) -> int:
            return students[email_key]

        A, R, S, AR, M, K, D, N = (user(s[1]) for s in STUDENTS)
        db.commit()

        # (owner, type, name, category, description, colour, location, days_ago_created, days_ago_event, extra_details)
        items = [
            (R, "found", "Black wireless earbuds", "Electronics",
             "Black wireless earbuds inside a matte blue charging case with a small white scuff on the lid. Found on a reading table near the periodicals section.",
             "Black", "Central Library", 13, 13, "Case has a tiny white sticker with the letters 'RK' on the bottom."),
            (S, "lost", "Black wireless earbuds", "Electronics",
             "Lost my black wireless earbuds with a blue charging case somewhere in the Central Library during afternoon study hours. The case has a small scuff on the lid.",
             "Black", "Central Library", 12, 12, "Tiny white sticker with 'AS' on the bottom of the case."),
            (M, "found", "College ID card", "ID Cards",
             "Student ID card in a clear plastic holder with a blue lanyard. Found near the issue counter at the Central Library.",
             "Blue", "Central Library", 11, 11, "Name on the card starts with the letter 'D'."),
            (D, "lost", "Student ID card with blue lanyard", "ID Cards",
             "I misplaced my college ID card in a transparent holder attached to a blue lanyard, most likely near the library issue counter.",
             "Blue", "Central Library", 10, 10, "USN ends with 071; holder has a small crack on the top-right corner."),
            (K, "found", "Stainless steel water bottle", "Water Bottles",
             "Silver stainless steel bottle with a black screw cap, around 1 litre. Found on a bench outside the Mechanical Block.",
             "Silver", "Mechanical Block", 9, 9, "A dent on the lower left side and the initials 'KB' scratched on the base."),
            (N, "lost", "Silver water bottle", "Water Bottles",
             "Silver stainless steel water bottle with a black cap. I think I left it on a bench outside the Mechanical Block after the morning lab session.",
             "Silver", "Mechanical Block", 8, 9, "There is a dent near the base and my initials scratched underneath."),
            (A, "lost", "Blue backpack", "Bags & Backpacks",
             "Navy blue laptop backpack with a front zip pocket and a small yellow keychain attached to the handle. Left in the canteen during lunch.",
             "Blue", "Canteen", 8, 8, "Yellow keychain shaped like a star, and a notebook with my name inside the laptop sleeve."),
            (AR, "found", "Blue backpack with yellow keychain", "Bags & Backpacks",
             "A navy blue backpack with a yellow star keychain on the top handle. Found resting on a chair near the canteen billing counter.",
             "Blue", "Canteen", 7, 7, "Contains a data structures textbook with a name written on the first page."),
            (AR, "lost", "Casio scientific calculator", "Electronics",
             "Black Casio scientific calculator with a slide-on cover. Lost during the electronics lab session in the first-floor lab.",
             "Black", "Electronics Block", 6, 6, "Name written in white marker on the back: 'Arjun P.'"),
            (R, "found", "Scientific calculator", "Electronics",
             "Black scientific calculator with a sliding hard cover, found on the last bench of the electronics lab. The back has a name written in white marker.",
             "Black", "Electronics Block", 5, 5, "White marker text on the back reads 'Arjun P.'"),
            (K, "lost", "Bunch of keys with red tag", "Keys",
             "Three keys on a steel ring with a red plastic tag and a small green charm. Lost somewhere near the main parking area.",
             "Red", "Parking Area", 5, 5, "The green charm glows in the dark and one key has a blue tape mark."),
            (S, "found", "Keys with red tag", "Keys",
             "A bunch of three keys on a ring with a red tag and a small green charm, found on the pavement near the main parking area.",
             "Red", "Parking Area", 4, 4, "Glow-in-the-dark green charm; one key is marked with blue tape."),
            (M, "lost", "Eyeglasses in brown case", "Spectacles",
             "Black rectangular-frame eyeglasses in a brown hard case. Lost in the main auditorium after the technical talk.",
             "Brown", "Main Auditorium", 4, 4, "Small scratch on the left lens near the hinge."),
            (N, "found", "Brown spectacle case", "Spectacles",
             "Brown hard spectacle case with a pair of black rectangular-frame eyeglasses inside. Found under a seat in the main auditorium.",
             "Brown", "Main Auditorium", 3, 3, "Left lens has a light scratch near the hinge."),
            (A, "found", "Yellow umbrella", "Umbrella",
             "Bright yellow foldable umbrella with a black curved handle, left near the entrance of the Main Block on a rainy afternoon.",
             "Yellow", "Main Block", 2, 2, "One rib is slightly bent and there is a small ink mark on the strap."),
            (D, "lost", "Yellow foldable umbrella", "Umbrella",
             "Compact yellow umbrella with a black curved handle. I accidentally left it near the Main Block entrance while rushing to class.",
             "Yellow", "Main Block", 1, 2, "The strap has a tiny blue ink mark and one rib is bent."),
            (K, "lost", "Brown leather wallet", "Wallet & Purse",
             "Brown bi-fold leather wallet with a library card and a bus pass inside. Lost in the canteen after lunch.",
             "Brown", "Canteen", 2, 2, "Library card in the name of Kiran Bhat; a small coin pocket with a broken zip."),
            (S, "found", "Black umbrella with wooden handle", "Umbrella",
             "Large black umbrella with a wooden handle, found near the college bus stand after the evening shuttle left.",
             "Black", "College Bus Stand", 1, 1, "Initials 'S.R.' written on the inner strap."),
        ]

        item_ids: list[int] = []
        for owner, item_type, name, category, description, colour, location, days_created, days_event, extra in items:
            created = _timestamp(days_created, RNG.randint(9, 18), RNG.randint(0, 55))
            event_day = max(0, days_event)
            item_id = Item.create(
                user_id=owner,
                item_type=item_type,
                name=name,
                category=category,
                description=description,
                color=colour,
                location=location,
                event_date=(date.today() - timedelta(days=event_day)).isoformat(),
                identifying_details=extra,
                image_filename=None,
                status="open",
                created_at=created,
            )
            item_ids.append(item_id)
            log_activity(owner, f"Reported a {item_type} item", "item", item_id, name, commit=False)
        db.commit()

        # Process match alerts chronologically so both reporters receive realistic notifications.
        for item_id in item_ids:
            process_new_item_matches(item_id)
        # The seeder writes notifications directly to avoid flooding the inbox: keep the newest ones per user.
        db.execute(
            """
            DELETE FROM notifications WHERE id NOT IN (
                SELECT id FROM (
                    SELECT id, ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY created_at DESC, id DESC) AS rank_no
                    FROM notifications
                ) WHERE rank_no <= 6
            )
            """
        )
        db.commit()

        def find_id(name_part: str, item_type: str) -> int:
            for item in items:
                if item[1] == item_type and name_part.lower() in item[2].lower():
                    return item_ids[items.index(item)]
            raise LookupError(name_part)

        # ---- Claims through the real workflow ----
        # 1) Lost ID card claimant claims the found ID card -> approved by admin.
        found_id_card = find_id("College ID card", "found")
        lost_id_card = find_id("Student ID card", "lost")
        claim_approved = Claim.create(
            found_id_card, D,
            "This is my student ID card. It has my photograph and the USN ending in 071. I lost it near the library issue counter "
            "on the same day the finder posted it. I can verify with my fee receipt and admit card.",
            "I have a photocopy of the ID card and can bring my library card as proof. The holder has a small crack on the top-right corner.",
            lost_id_card,
            created_at=_timestamp(9, 15, 20),
        )
        Item.set_status(found_id_card, "pending_claim")
        log_activity(D, "Submitted an ownership claim", "claim", claim_approved, "College ID card", commit=False)
        db.commit()
        Claim.review(claim_approved, "approved", "Verified the USN, photograph and the cracked card holder against the finder's report. Handover completed at the lost & found desk.", admin["id"])

        # 2) Water bottle claim -> pending review.
        found_bottle = find_id("Stainless steel water bottle", "found")
        lost_bottle = find_id("Silver water bottle", "lost")
        claim_pending = Claim.create(
            found_bottle, N,
            "This looks like my bottle. The dent on the lower left side and the scratched initials 'KB' are exactly what mine has. "
            "I left it on the bench outside the Mechanical Block before my morning lab.",
            "I can show a photo of the bottle taken at home and the billing receipt from the store.",
            lost_bottle,
            created_at=_timestamp(1, 11, 40),
        )
        Item.set_status(found_bottle, "pending_claim")
        log_activity(N, "Submitted an ownership claim", "claim", claim_pending, "Stainless steel water bottle", commit=False)
        db.commit()

        # 3) Calculator claim -> pending review.
        found_calc = find_id("Scientific calculator", "found")
        lost_calc = find_id("Casio scientific calculator", "lost")
        claim_calc = Claim.create(
            found_calc, AR,
            "The calculator is mine. My name 'Arjun P.' is written in white marker on the back, and I lost it in the electronics lab "
            "first-floor session on the same day.",
            "I have the original Casio warranty card with the serial number and a lab record signed on that date.",
            lost_calc,
            created_at=_timestamp(0, 9, 25),
        )
        Item.set_status(found_calc, "pending_claim")
        log_activity(AR, "Submitted an ownership claim", "claim", claim_calc, "Scientific calculator", commit=False)
        db.commit()

        # 4) Keys claim -> rejected (weak evidence), item returns to open.
        found_keys = find_id("Keys with red tag", "found")
        claim_rejected = Claim.create(
            found_keys, K,
            "I lost a bunch of keys with a red tag near the parking area. I think these might be mine because I always keep my keys on a red tag.",
            "No additional proof available right now.",
            None,
            created_at=_timestamp(2, 16, 10),
        )
        Item.set_status(found_keys, "pending_claim")
        log_activity(K, "Submitted an ownership claim", "claim", claim_rejected, "Keys with red tag", commit=False)
        db.commit()
        Claim.review(claim_rejected, "rejected", "The claim does not describe a unique feature such as the green glow charm or the blue tape mark. Please visit the lost & found desk with a photograph or a witness if you believe this is yours.", admin["id"])

        log_activity(admin["id"], "Seeded demo dataset", "system", None, f"{len(items)} item reports, 4 ownership claims")
        db.commit()

        summary = {
            "students": len(STUDENTS),
            "items": len(items),
            "pending_claims": Claim.stats()["pending"],
            "approved_claims": Claim.stats()["approved"],
        }
        print("Demo data ready:", summary)
        return summary


if __name__ == "__main__":
    seed(reset="--reset" in sys.argv)
