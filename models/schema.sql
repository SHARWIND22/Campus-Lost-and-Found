-- Campus Lost & Found Management System - SQLite schema
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name     TEXT NOT NULL CHECK(length(trim(full_name)) BETWEEN 2 AND 80),
    email         TEXT NOT NULL UNIQUE COLLATE NOCASE CHECK(length(email) <= 120),
    student_id    TEXT UNIQUE COLLATE NOCASE,
    department    TEXT,
    phone         TEXT,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'student' CHECK(role IN ('student', 'admin')),
    is_active     INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0, 1)),
    created_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS items (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id             INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    type                TEXT NOT NULL CHECK(type IN ('lost', 'found')),
    name                TEXT NOT NULL CHECK(length(trim(name)) BETWEEN 2 AND 100),
    category            TEXT NOT NULL CHECK(length(trim(category)) BETWEEN 2 AND 60),
    description         TEXT NOT NULL CHECK(length(trim(description)) BETWEEN 10 AND 1500),
    color               TEXT NOT NULL CHECK(length(trim(color)) BETWEEN 2 AND 40),
    location            TEXT NOT NULL CHECK(length(trim(location)) BETWEEN 2 AND 120),
    event_date          TEXT NOT NULL,
    identifying_details TEXT CHECK(identifying_details IS NULL OR length(identifying_details) <= 1000),
    image_filename      TEXT,
    status              TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open', 'pending_claim', 'returned', 'archived')),
    created_at          TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at          TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_items_type_status ON items(type, status);
CREATE INDEX IF NOT EXISTS idx_items_category ON items(category);
CREATE INDEX IF NOT EXISTS idx_items_user ON items(user_id);
CREATE INDEX IF NOT EXISTS idx_items_created ON items(created_at);
CREATE INDEX IF NOT EXISTS idx_items_event_date ON items(event_date);

CREATE TABLE IF NOT EXISTS claims (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id          INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    claimant_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    lost_item_id     INTEGER REFERENCES items(id) ON DELETE SET NULL,
    message          TEXT NOT NULL CHECK(length(trim(message)) BETWEEN 15 AND 1500),
    supporting_info  TEXT CHECK(supporting_info IS NULL OR length(supporting_info) <= 1000),
    status           TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending', 'approved', 'rejected')),
    admin_note       TEXT CHECK(admin_note IS NULL OR length(admin_note) <= 1000),
    reviewed_by      INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at       TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    reviewed_at      TEXT,
    CHECK(claimant_id != 0),
    CHECK(lost_item_id IS NULL OR lost_item_id != item_id)
);

CREATE INDEX IF NOT EXISTS idx_claims_item ON claims(item_id);
CREATE INDEX IF NOT EXISTS idx_claims_claimant ON claims(claimant_id);
CREATE INDEX IF NOT EXISTS idx_claims_status ON claims(status);
-- A student can have only one pending claim on the same item at a time.
CREATE UNIQUE INDEX IF NOT EXISTS idx_claims_one_pending_per_user_item
    ON claims(item_id, claimant_id) WHERE status = 'pending';

CREATE TABLE IF NOT EXISTS notifications (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title      TEXT NOT NULL,
    message    TEXT NOT NULL,
    type       TEXT NOT NULL DEFAULT 'system' CHECK(type IN ('match', 'claim', 'status', 'system')),
    link       TEXT,
    is_read    INTEGER NOT NULL DEFAULT 0 CHECK(is_read IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_notifications_user_read ON notifications(user_id, is_read);
CREATE INDEX IF NOT EXISTS idx_notifications_created ON notifications(created_at);

CREATE TABLE IF NOT EXISTS match_alerts (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    item_id         INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    matched_item_id INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    score           REAL NOT NULL DEFAULT 0,
    created_at      TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE(user_id, item_id, matched_item_id)
);

CREATE INDEX IF NOT EXISTS idx_match_alerts_user ON match_alerts(user_id);

CREATE TABLE IF NOT EXISTS activity_logs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    action      TEXT NOT NULL,
    entity_type TEXT,
    entity_id   INTEGER,
    details     TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_activity_created ON activity_logs(created_at);
