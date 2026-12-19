# MITE Campus Lost & Found

A complete **Lost & Found Management System for MITE (Mangalore Institute of Technology & Engineering)**. Students can report lost or found items, browse campus listings, get automatic **AI-assisted match suggestions**, and submit private ownership claims. Administrators review claims, manage items and users, and monitor activity from a dedicated dashboard.

Built with **Flask + SQLite + scikit-learn** on the backend and **Bootstrap 5 + vanilla JavaScript + Chart.js** on the frontend. Everything runs locally — no external API keys, paid services, or internet connection are required.

---

## Highlights

**For students**
- Register and sign in with a hashed password; role-based access keeps admin pages separate.
- Rich dashboard with personal stats, recent activity, and quick actions.
- Report a **lost** or **found** item with category, colour, campus location, date, description, private identifying details, and an optional photo.
- Browse and search all open items with filters (type, category, status, location, keyword), sorting, and pagination.
- Item detail pages with a match gallery. Contact details stay private — public pages only show "A MITE student".
- **AI match suggestions** (TF-IDF + cosine similarity) on every item, with human-readable reason signals.
- **Private claims**: submit a claim on a found item with proof of ownership and an optional link to your own lost-item report; only the claimant and admins can read it. One pending claim per user per item.
- Notifications for new matches, claim decisions, and item status changes, with unread counters and "mark all as read".
- Edit or remove your own reports while they are still open.

**For administrators**
- Dashboard with live Chart.js charts computed from real database rows: 14-day lost/found reports, items by category, and claims by status.
- Pending-claims queue and full claim history with approve/reject actions (with optional reviewer note).
- Approving a claim atomically marks the item as returned, rejects competing pending claims, and notifies everyone involved.
- Item management: edit any item, change status (open / matched / returned / archived), delete items and their images safely.
- User management: activate/deactivate accounts and change roles (with safeguards against locking yourself out).
- Activity log of key actions across the system.

**Every figure is real.** Counters, charts, notifications, matches, and activity entries are all computed from SQLite rows — there are no placeholder stats or dead buttons.

**Landing page motion** (additive layer in `static/css/home.css` + `static/js/home.js`, loaded only by the home page):
- Word-by-word hero headline entrance, with the gradient phrase animating as one unit.
- Scroll-linked depth: hero background, orbs and copy drift and fade at different rates as you scroll; the "How it works" connector line draws itself left to right with scroll progress; the CTA background shifts in parallax.
- Directional scroll reveals (`flip`, `zoom`, `left`, `right`, `blur`) as the hero, steps, feature cards, category tiles and CTA enter the viewport.
- Interactive: a live board that tilts in 3D and catches a cursor-following glow, cards that tilt with a pointer spotlight and icon pop, magnetic hero/CTA buttons, click ripples, a scroll cue, a section dot navigator (wide screens), and a "What the matcher weighs" explorer whose values mirror `services/matching.py` (name ×4, category ×3, colour/location/description ×2, private details never used).
- All motion is disabled under `prefers-reduced-motion: reduce`, and the page is fully readable and static without JavaScript.

---

## MITE branding

The supplied official assets are used throughout the interface:

| Asset | Location | Used in |
| --- | --- | --- |
| MITE logo (`73×109`) | `static/images/mite_logo.png` | Navbar, login, register, footer, error pages |
| MITE campus background (`1922×689`) | `static/images/mite_background.jpg` | Landing hero, auth pages, call-to-action band |

The untouched originals remain in `assets/`. No replacement logos were generated.

---

## Tech stack

| Layer | Technology |
| --- | --- |
| Backend | Python, Flask 3.1 |
| Database | SQLite (via `sqlite3`, schema in `models/schema.sql`) |
| Matching | scikit-learn TF-IDF vectorizer + cosine similarity |
| Images | Pillow (validation, re-encoding, resizing) |
| Frontend | Jinja2 templates, Bootstrap 5.3.3, Bootstrap Icons 1.11.3, vanilla JS, Chart.js 4.4.7 |
| Fonts | Google Fonts (`Plus Jakarta Sans`, `DM Sans`) with system font fallback |
| Tests | pytest |

Bootstrap, Bootstrap Icons and Chart.js are vendored locally under `static/vendor/`, so the interface works offline. Only the web fonts load from a CDN; if you are offline they fall back to system fonts.

---

## Project structure

```
.
├── app.py                  # App factory, error handlers, template filters, entry point
├── config.py               # Environment-driven configuration
├── seed.py                 # Demo data seeder (real model/service calls)
├── requirements.txt
├── .env.example            # Template for local configuration (copy to .env)
├── .gitignore
├── assets/                 # Original supplied MITE assets
├── instance/               # SQLite database (created at runtime, git-ignored)
├── models/
│   ├── schema.sql          # Tables, indexes, and constraints
│   ├── database.py         # Connection handling, init_db, admin seeding
│   ├── user.py             # Users + auth helpers
│   ├── item.py             # Items, search/filter queries
│   └── claim.py            # Claims + approve/reject workflow
├── routes/
│   ├── main.py             # Landing page, /health
│   ├── auth.py             # Register, login, logout
│   ├── student.py          # Dashboard, report, browse, item details, matches
│   ├── claims.py           # Claim list, details, submission
│   ├── notifications.py    # Notification list, open, read, read-all
│   └── admin.py            # Admin dashboard, items, claims, users, activity
├── services/
│   ├── security.py         # Login/admin decorators, CSRF, safe redirects
│   ├── matching.py         # TF-IDF + cosine matching engine
│   ├── uploads.py          # Safe image handling
│   ├── item_form.py        # Server-side form validation
│   ├── notification.py     # Notification creation
│   ├── activity.py         # Activity logging
│   └── helpers.py          # Shared formatting/query helpers
├── templates/              # Jinja2 templates (student pages, admin/, errors/, partials/)
├── static/
│   ├── css/                # app.css, pages.css, details.css, home.css (landing page motion)
│   ├── js/                 # app.js, admin-charts.js, home.js (landing page motion)
│   ├── images/             # MITE logo + background
│   ├── vendor/             # Bootstrap, Bootstrap Icons, Chart.js
│   └── uploads/            # User-uploaded item photos (git-ignored)
└── tests/                  # pytest suite (auth, items, matching, claims, admin)
```

---

## Getting started

### Prerequisites

- Python 3.11 or newer (developed and tested on Python 3.15)
- `pip` (bundled with Python)
- No database server, Node.js, or API keys needed

### 1. Create and activate a virtual environment

Run these from the project root.

**Windows PowerShell**
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```
If script execution is blocked, either run `Set-ExecutionPolicy -Scope Process Bypass` for this session first, or skip activation and call `.\.venv\Scripts\python.exe` directly in every command below.

**Windows Command Prompt**
```bat
py -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies

```powershell
pip install -r requirements.txt
```

### 3. Configure the environment

Copy the template and fill in real values:

```powershell
Copy-Item .env.example .env
```

| Variable | Required | Purpose |
| --- | --- | --- |
| `SECRET_KEY` | Yes | Signs session cookies and CSRF tokens. Use a long random value. |
| `ADMIN_EMAIL` | Yes | Email of the administrator account created on first start. |
| `ADMIN_PASSWORD` | Yes | Password for that administrator account. |
| `ADMIN_NAME` | No | Display name for the administrator (default `Campus Admin`). |
| `FLASK_DEBUG` | No | `1` enables Flask debug mode; keep `0` for normal use. |
| `APP_TIMEZONE` | No | Timezone for displayed dates (default `Asia/Kolkata`). |
| `DATABASE_PATH` | No | Override the SQLite file location (default `instance/database.db`). |
| `UPLOAD_FOLDER` | No | Override the uploads folder (default `static/uploads`). |
| `SESSION_COOKIE_SECURE` | No | Set to `1` when serving over HTTPS. |
| `HOST` / `PORT` | No | Bind address for `python app.py` (default `127.0.0.1:5000`). |

Generate a strong secret key with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

> **Keep `.env` private.** It is listed in `.gitignore`; never commit it or paste its contents into chats or issues.

**About the admin account:** the administrator is created automatically the first time the app starts, using `ADMIN_EMAIL` / `ADMIN_PASSWORD` / `ADMIN_NAME`. Changing `ADMIN_PASSWORD` in `.env` later does **not** update an existing account. If `ADMIN_EMAIL` already belongs to a student account, the app refuses to escalate it and logs an error instead. Because the admin is created from `.env`, `seed.py --reset` keeps your admin login working.

### 4. (Optional) Load demo data

A fresh database starts empty, which is fine for real use. For a populated demo:

```powershell
python seed.py --reset
```

This rebuilds the database with **8 students, 18 items, 4 claims** (1 approved, 2 pending, 1 rejected), match alerts, notifications, and activity logs. Every row is created through the real models and services, so matches and notifications are genuine.

- Without `--reset`, `seed.py` seeds only when the items table is empty.
- `--reset` **wipes** users, items, claims, notifications, match alerts, and activity logs first. Only use it on a demo database you can discard.

Demo student accounts (all share the password `Student@123`):

| Name | Email |
| --- | --- |
| Ananya Shetty | `ananya.shetty@mite.edu.in` |
| Rohan Kamath | `rohan.kamath@mite.edu.in` |
| Sneha Rao | `sneha.rao@mite.edu.in` |
| Arjun Poojary | `arjun.poojary@mite.edu.in` |
| Meera Nair | `meera.nair@mite.edu.in` |
| Kiran Bhat | `kiran.bhat@mite.edu.in` |
| Diya Hegde | `diya.hegde@mite.edu.in` |
| Nikhil Shenoy | `nikhil.shenoy@mite.edu.in` |

The admin login is the `ADMIN_EMAIL` / `ADMIN_PASSWORD` you set in `.env`.

### 5. Run the app

```powershell
python app.py
```

Open <http://127.0.0.1:5000> in your browser. On startup the app creates missing tables and the admin account automatically. You can also initialise explicitly with:

```powershell
flask --app app init-db
```

---

## Demo walkthrough

1. Sign in as **Ananya Shetty** (`ananya.shetty@mite.edu.in` / `Student@123`).
2. Open **Matches** or an item page to see AI match suggestions with reason signals.
3. Report a new item (for example, a lost item that resembles an existing found item). A notification is created for users with a strong match.
4. Open the notification bell to see match and claim updates.
5. Sign out and sign in as the **admin** (from `.env`). Review the pending claims queue, approve or reject a claim, and watch the item status, notifications, and charts update.
6. Try opening another student's claim URL or an admin page as a student — you should get a 403 or a redirect.

---

## How AI matching works

Matching is **local and offline**, powered by scikit-learn:

1. Each item is turned into a weighted text document:
   - **name ×4**, **category ×3**, **colour ×2**, **location ×2**, **description ×2**
   - `identifying_details` (private ownership proof) are **never** included, so private clues never leak into match explanations or alerts.
2. Documents are vectorised with a TF-IDF vectorizer using word **and** character n-grams, which tolerates small spelling differences.
3. Cosine similarity is computed between the item and candidate items of the opposite type (lost ↔ found) while still open.
4. Results above `MATCH_THRESHOLD = 0.18` are shown as suggestions with a percentage and human-readable signals (shared words, category, colour, location).
5. When a new item is posted, the top matches above `NOTIFY_THRESHOLD = 0.28` trigger notifications for the other item's owner (up to 3 alerts).

Thresholds and weights live at the top of `services/matching.py`.

> **Similarity is a hint, not proof.** A high score only means two descriptions overlap. Ownership is decided by a human: the claimant submits private proof and an administrator reviews and approves or rejects the claim.

---

## Claims workflow

1. A student who believes an item is theirs opens the item and submits a **private claim** with proof of ownership.
2. Only one **pending** claim per student per item is allowed (enforced by a partial unique index in SQLite as well as in the UI).
3. The claim is visible only to its author and to administrators.
4. An admin opens the claim, reads the proof, and **approves** or **rejects** it, optionally adding a note.
5. **On approval** (in one transaction): the claim becomes approved, the item becomes **returned**, other pending claims on the same item are rejected, and the claimant, competing claimants, and item owner are notified.
6. **On rejection**: the claimant is notified with the reviewer's note and the item stays open (or keeps its other pending claims). The claimant may submit a new claim with fresh proof as long as the item still accepts claims — only *pending* claims are limited to one per student per item.

---

## Security notes

- **Passwords** are stored only as Werkzeug hashes.
- **Sessions** use `HttpOnly` and `SameSite=Lax` cookies; set `SESSION_COOKIE_SECURE=1` behind HTTPS. Login and admin routes are protected by server-side decorators, and every admin blueprint request is re-checked.
- **CSRF**: every state-changing request requires a per-session token, sent via a hidden field or the `X-CSRF-Token` header. Failures return a generic 400.
- **SQL injection**: all queries use parameter binding.
- **Uploads**: only `png`, `jpg`, `jpeg`, `webp`; max 5 MB per image and 8 MB per request; Pillow verifies and fully loads each image (rejecting disguised files), re-encodes it with EXIF stripped, caps dimensions at 1600 px, and stores it under a random hex name in `static/uploads/`. Deleting an item deletes its image after a safe path check.
- **Private data**: claim text is only readable by its author and admins; student emails and phone numbers are shown only to admins.
- **Output escaping**: Jinja2 auto-escaping is on for all templates.
- **Headers**: responses include `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy`, and `Permissions-Policy`; HTML pages are sent with `Cache-Control: no-store` so private pages are not cached.
- **Redirects**: `next` URLs are validated to be local paths only.
- **Server-side validation**: every form is validated on the server, regardless of client-side hints.

This is a course/campus project configured for local use. Before exposing it to the internet, run it behind a production WSGI server with HTTPS and change the defaults.

---

## Configuration reference for matching & uploads

| Setting | Value | Where |
| --- | --- | --- |
| Match suggestion threshold | `0.18` | `services/matching.py` |
| Match notification threshold | `0.28` | `services/matching.py` |
| Max alerts per new item | `3` | `services/matching.py` |
| Max image size | 5 MB | `config.py` (`MAX_IMAGE_SIZE`) |
| Max request size | 8 MB | `config.py` (`MAX_CONTENT_LENGTH`) |
| Max image dimension | 1600 px | `config.py` (`MAX_IMAGE_DIMENSION`) |
| Items per page | 9 | `config.py` (`ITEMS_PER_PAGE`) |
| Admin tables per page | 12 | `config.py` (`TABLE_PER_PAGE`) |

---

## Testing

The suite uses pytest with temporary databases and upload folders, so it never touches your real `instance/database.db` or uploads.

```powershell
python -m pytest -q
```

Current status: **38 tests passing**, covering:

- **Auth**: registration validation, duplicate email, login/logout, role redirects, protected routes, CSRF rejection.
- **Items**: creating lost/found reports, validation, browse filters, ownership checks on edit/delete, upload rejection of fake images, privacy of identifying details on public pages.
- **Matching**: private `identifying_details` excluded from match documents, no self-user matches, sensible ranking of related items.
- **Claims**: one pending claim per user/item, privacy (other students get 403), approve/reject effects, notifications.
- **Admin**: access control for students, item status changes, user activation/role safeguards, claim review.

To verify a running server end-to-end, use the `/health` endpoint:

```powershell
Invoke-RestMethod http://127.0.0.1:5000/health
```

---

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `py` is not recognised (Windows) | Try `python -m venv .venv` or `python3`. |
| `Activate.ps1` cannot be loaded | Run `Set-ExecutionPolicy -Scope Process Bypass` in that PowerShell window, or call `.\.venv\Scripts\python.exe` directly. |
| `ModuleNotFoundError` when running `python app.py` | The virtual environment is not active — activate it or use `.\.venv\Scripts\python.exe`. |
| Admin login fails | The admin account is created only on first start, from `.env`. Check `ADMIN_EMAIL` and `ADMIN_PASSWORD` in `.env`. Changing them later does not update an existing admin. To start fresh, stop the app, delete `instance/database.db` (this wipes all local data), and start again. |
| Demo logins fail after changing `ADMIN_EMAIL` | Run `python seed.py --reset` again. |
| "Upload too large" (413) | Photos must be ≤ 5 MB and the whole form ≤ 8 MB. |
| Port 5000 is already in use | Set `PORT=5001` in your environment before `python app.py`. |
| Charts or sidebar icons look broken offline | Ensure `static/vendor/` is intact. Fonts fall back to system fonts offline. |

---

## License / usage

Created for MITE campus use. MITE logo and campus imagery belong to Mangalore Institute of Technology & Engineering and are used here as supplied.
