# MITE Campus Lost & Found

A web-based lost and found management system for **Mangalore Institute of Technology & Engineering (MITE)**. Students report and search for items, receive AI-assisted match suggestions and submit private ownership claims. Administrators review claims and manage the platform from a dedicated dashboard.

![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![Flask](https://img.shields.io/badge/Flask-3.1-black)
![SQLite](https://img.shields.io/badge/Database-SQLite-07405e)
![Tests](https://img.shields.io/badge/Tests-38-brightgreen)

## Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Getting Started](#getting-started)
- [Demo Data](#demo-data)
- [How Matching Works](#how-matching-works)
- [Claims Workflow](#claims-workflow)
- [Security](#security)
- [Project Structure](#project-structure)
- [Testing](#testing)
- [Troubleshooting](#troubleshooting)

## Features

### Students

- Secure registration and login, with a personal dashboard.
- Report lost or found items with category, colour, location, date, description, private identifying details and an optional photo.
- Search, filter and sort listings.
- View match suggestions with the reasons behind them.
- Submit private ownership claims on found items.
- Receive notifications for matches, claim decisions and status changes.
- Edit or remove your own reports while they are open.

### Administrators

- Live charts for reports, categories and claim status.
- Approve or reject claims, with optional reviewer notes.
- Manage items, user accounts and roles.
- Review a log of key system activity.

## Tech Stack

| Layer | Technology |
| --- | --- |
| Backend | Python, Flask 3.1 |
| Database | SQLite |
| Matching | scikit-learn (TF-IDF and cosine similarity) |
| Image processing | Pillow |
| Frontend | Jinja2, Bootstrap 5.3, vanilla JavaScript, Chart.js |
| Testing | pytest |

No external API keys or paid services are required. Bootstrap, Bootstrap Icons and Chart.js are bundled locally. Web fonts load from Google Fonts and fall back to system fonts when offline.

## Getting Started

### Prerequisites

- Python 3.11 or newer
- `pip`

### 1. Create a virtual environment

Run these commands from the project root.

**Windows (PowerShell)**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure the environment

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

| Variable | Required | Description |
| --- | --- | --- |
| `SECRET_KEY` | Yes | Signs session cookies and CSRF tokens |
| `ADMIN_EMAIL` | Yes | Administrator email |
| `ADMIN_PASSWORD` | Yes | Administrator password |
| `ADMIN_NAME` | No | Administrator display name (default: `Campus Admin`) |
| `FLASK_DEBUG` | No | Set to `1` for debug mode |
| `APP_TIMEZONE` | No | Display timezone (default: `Asia/Kolkata`) |
| `DATABASE_PATH` | No | SQLite file location (default: `instance/database.db`) |
| `UPLOAD_FOLDER` | No | Upload directory (default: `static/uploads`) |
| `SESSION_COOKIE_SECURE` | No | Set to `1` when serving over HTTPS |
| `HOST` / `PORT` | No | Server address (default: `127.0.0.1:5000`) |

Generate a secret key with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

> **Note:** Never commit your `.env` file. The administrator account is created on first start, and later changes to `ADMIN_PASSWORD` do not update it.

### 4. Run the application

```bash
python app.py
```

Open `http://127.0.0.1:5000` in your browser. Database tables are created automatically.

## Demo Data

To populate the application with 8 students, 18 items and 4 claims:

```bash
python seed.py --reset
```

> **Warning:** `--reset` erases all existing data. Use it only on a demo database.

Sign in with `ananya.shetty@mite.edu.in` and the password `Student@123` to explore the student view. Use the credentials in your `.env` file for the admin view. Demo accounts are for local testing only.

## How Matching Works

Matching runs locally using TF-IDF vectorisation and cosine similarity, comparing lost items with found items.

| Field | Weight |
| --- | --- |
| Name | ×4 |
| Category | ×3 |
| Colour, location, description | ×2 each |

- Results scoring above **0.18** appear as suggestions.
- Scores above **0.28** notify the other item's owner (up to 3 alerts per new item).
- Private identifying details are never used in matching.

A match is only a suggestion. Ownership is always verified by an administrator.

## Claims Workflow

1. A student submits a private claim with proof of ownership.
2. An administrator reviews the claim and approves or rejects it.
3. On approval, the item is marked as returned, competing claims are rejected and those involved are notified.
4. On rejection, the claimant is notified and may submit new proof while the item still accepts claims.

Each student can have only one pending claim per item.

## Security

- Passwords are stored as Werkzeug hashes.
- CSRF protection on all state-changing requests.
- Parameterised SQL queries and auto-escaped templates.
- Server-side validation, role checks and safe redirects.
- Uploaded images are verified, re-encoded, stripped of EXIF data and renamed. Limit: 5 MB, PNG, JPG, JPEG or WEBP.
- Claim details are visible only to the claimant and administrators.

Before using in production, serve the application through a production WSGI server over HTTPS.

## Project Structure

```
.
├── app.py              # Application factory and entry point
├── config.py           # Configuration
├── seed.py             # Demo data seeder
├── requirements.txt
├── .env.example
├── assets/             # Original MITE assets
├── models/             # Database schema and data access
├── routes/             # Application routes
├── services/           # Matching, security, uploads and notifications
├── templates/          # Jinja2 templates
├── static/             # CSS, JavaScript, images and vendor files
└── tests/              # pytest suite
```

## Testing

```bash
python -m pytest -q
```

The suite contains 38 tests covering authentication, items, matching, claims and administration. It uses temporary databases, so your data is not affected.

## Troubleshooting

| Problem | Solution |
| --- | --- |
| `py` is not recognised | Use `python` instead |
| PowerShell blocks activation | Run `Set-ExecutionPolicy -Scope Process Bypass` |
| `ModuleNotFoundError` | Activate the virtual environment and reinstall dependencies |
| Admin login fails | Check `.env`. Deleting `instance/database.db` recreates the account but erases all data |
| Port 5000 is in use | Set the `PORT` variable to another value |

## Usage

Created for MITE campus use. The MITE logo and campus imagery belong to Mangalore Institute of Technology & Engineering.