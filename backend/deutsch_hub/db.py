"""SQLite storage for everything that changes: progress, SRS, user cards, known words."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Iterator

from deutsch_hub import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS exercise_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exercise_id TEXT NOT NULL,
    lesson_id TEXT NOT NULL,
    correct INTEGER NOT NULL,
    given TEXT,
    ts TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS lesson_views (
    lesson_id TEXT NOT NULL,
    view TEXT NOT NULL,
    done_at TEXT NOT NULL,
    PRIMARY KEY (lesson_id, view)
);
CREATE TABLE IF NOT EXISTS user_cards (
    id TEXT PRIMARY KEY,
    deck TEXT NOT NULL,
    kind TEXT NOT NULL,
    data TEXT NOT NULL,          -- JSON with the Card fields
    context_de TEXT,             -- sentence from the book
    text_id TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS srs (
    card_id TEXT PRIMARY KEY,
    ease REAL NOT NULL DEFAULT 2.5,
    interval_days INTEGER NOT NULL DEFAULT 0,
    reps INTEGER NOT NULL DEFAULT 0,
    lapses INTEGER NOT NULL DEFAULT 0,
    due TEXT NOT NULL,
    last_review TEXT,
    added_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    card_id TEXT NOT NULL,
    grade TEXT NOT NULL,
    ts TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS known_words (
    lemma TEXT PRIMARY KEY,
    status TEXT NOT NULL CHECK (status IN ('known', 'ignored')),
    ts TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS diagnostic_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    diagnostic_id TEXT NOT NULL,
    answers TEXT NOT NULL,
    result TEXT NOT NULL,
    ts TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS activity (
    day TEXT NOT NULL,
    kind TEXT NOT NULL,
    count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (day, kind)
);
CREATE TABLE IF NOT EXISTS reading_progress (
    text_id TEXT PRIMARY KEY,
    part INTEGER NOT NULL DEFAULT 0,
    paragraph INTEGER NOT NULL DEFAULT 0,
    finished INTEGER NOT NULL DEFAULT 0,
    ts TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS daily_log (
    day TEXT NOT NULL,
    step TEXT NOT NULL,
    data TEXT,
    ts TEXT NOT NULL,
    PRIMARY KEY (day, step)
);
CREATE TABLE IF NOT EXISTS writing_submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT,
    text TEXT NOT NULL,
    result TEXT NOT NULL,
    score REAL,
    ts TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS writing_errors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    submission_id INTEGER NOT NULL,
    rule_id TEXT NOT NULL,
    original TEXT NOT NULL,
    correction TEXT NOT NULL,
    explanation TEXT,
    card_id TEXT,
    ts TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def today() -> str:
    return date.today().isoformat()


def connect(path: Path | None = None) -> sqlite3.Connection:
    path = path or config.DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(SCHEMA)
    return conn


_conn: sqlite3.Connection | None = None


def get_conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = connect()
    return _conn


def set_conn(conn: sqlite3.Connection | None) -> None:
    """Used by tests to inject a temporary database."""
    global _conn
    _conn = conn


@contextmanager
def tx() -> Iterator[sqlite3.Connection]:
    conn = get_conn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def log_activity(kind: str, n: int = 1) -> None:
    with tx() as c:
        c.execute(
            "INSERT INTO activity(day, kind, count) VALUES (?,?,?) "
            "ON CONFLICT(day, kind) DO UPDATE SET count = count + excluded.count",
            (today(), kind, n),
        )


def get_setting(key: str, default=None):
    row = get_conn().execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return json.loads(row["value"]) if row else default


def set_setting(key: str, value) -> None:
    with tx() as c:
        c.execute(
            "INSERT INTO settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, json.dumps(value)),
        )
