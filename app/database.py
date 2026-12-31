import sqlite3
from contextlib import contextmanager

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password TEXT,
    google_sub TEXT,
    verified INTEGER NOT NULL DEFAULT 0,
    is_recruiter INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS resets (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS scans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    report_id TEXT NOT NULL,
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    experience TEXT NOT NULL,
    score INTEGER NOT NULL,
    threshold INTEGER NOT NULL,
    matched TEXT NOT NULL,
    missing TEXT NOT NULL,
    file TEXT NOT NULL,
    created INTEGER NOT NULL,
    UNIQUE (user_id, report_id, file)
);
CREATE TABLE IF NOT EXISTS jds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    text TEXT NOT NULL,
    created INTEGER NOT NULL
);
"""


@contextmanager
def connect():
    db = sqlite3.connect(config.DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    try:
        with db:
            yield db
    finally:
        db.close()


def init():
    with connect() as db:
        db.executescript(SCHEMA)
        columns = [c["name"] for c in db.execute("PRAGMA table_info(users)")]
        if "role" not in columns:  # databases made by the earlier version
            db.execute("ALTER TABLE users ADD COLUMN role TEXT")
        columns = [c["name"] for c in db.execute("PRAGMA table_info(scans)")]
        if "email" not in columns:
            db.execute("ALTER TABLE scans ADD COLUMN email TEXT NOT NULL DEFAULT ''")
            db.execute("ALTER TABLE scans ADD COLUMN emailed INTEGER NOT NULL DEFAULT 0")
