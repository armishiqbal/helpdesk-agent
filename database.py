"""
database.py
SQLite database tables. This file does not contain any data.
Data comes from CSV files in the data/ folder (import_data.py).
"""

import sqlite3
from datetime import datetime

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS students (
    student_id TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    semester   INTEGER NOT NULL,
    phone      TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS marks (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id TEXT NOT NULL REFERENCES students(student_id),
    course     TEXT NOT NULL,
    marks      INTEGER NOT NULL,
    UNIQUE (student_id, course)
);

CREATE TABLE IF NOT EXISTS faq (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    question TEXT UNIQUE NOT NULL,
    answer   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tickets (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    student_id TEXT NOT NULL,
    subject    TEXT NOT NULL,
    details    TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'open'
);

CREATE TABLE IF NOT EXISTS audit_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    logged_at  TEXT NOT NULL,
    student_id TEXT NOT NULL,
    tool       TEXT NOT NULL,
    arguments  TEXT NOT NULL,
    outcome    TEXT NOT NULL
);
"""


def get_connection():
    conn = sqlite3.connect(config.DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    conn.executescript(SCHEMA)
    # Add the phone column if it does not exist in the old database
    columns = [r["name"] for r in conn.execute("PRAGMA table_info(students)")]
    if "phone" not in columns:
        conn.execute("ALTER TABLE students ADD COLUMN phone TEXT NOT NULL DEFAULT ''")
    conn.commit()
    conn.close()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_student(student_id):
    """Returns student information as a dictionary, or None if the ID does not exist in the database."""
    conn = get_connection()
    row = conn.execute(
        "SELECT student_id, name, semester FROM students WHERE student_id = ?",
        (student_id.strip().upper(),),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def log_audit(student_id, tool, arguments, outcome):
    conn = get_connection()
    conn.execute(
        "INSERT INTO audit_log (logged_at, student_id, tool, arguments, outcome) VALUES (?, ?, ?, ?, ?)",
        (now(), student_id, tool, arguments, outcome[:300]),
    )
    conn.commit()
    conn.close()
