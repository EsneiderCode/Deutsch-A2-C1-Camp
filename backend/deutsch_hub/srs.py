"""SM-2 spaced repetition with four buttons (Otra vez / Difícil / Bien / Fácil).

Pure function `schedule()` is what the tests exercise; the DB helpers wrap it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from deutsch_hub import db

Grade = Literal["again", "hard", "good", "easy"]
QUALITY: dict[str, int] = {"again": 1, "hard": 3, "good": 4, "easy": 5}
MIN_EASE = 1.3


@dataclass(frozen=True)
class CardState:
    ease: float = 2.5
    interval_days: int = 0
    reps: int = 0
    lapses: int = 0


def schedule(state: CardState, grade: Grade) -> CardState:
    """Return the new state after answering with `grade` (SM-2, Anki-like buttons)."""
    q = QUALITY[grade]
    ease = max(MIN_EASE, state.ease + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)))
    if grade == "again":
        # Lapse: relearn tomorrow (0 = same session in the UI, we show it again today).
        return CardState(ease=ease, interval_days=0, reps=0, lapses=state.lapses + 1)
    reps = state.reps + 1
    if reps == 1:
        interval = 1 if grade != "easy" else 3
    elif reps == 2:
        interval = 3 if grade == "hard" else 6 if grade == "good" else 8
    else:
        factor = {"hard": 1.2, "good": ease, "easy": ease * 1.3}[grade]
        interval = max(state.interval_days + 1, round(state.interval_days * factor))
    return CardState(ease=round(ease, 3), interval_days=interval, reps=reps, lapses=state.lapses)


def next_intervals(state: CardState) -> dict[str, int]:
    """Preview shown under each button ("1 d", "6 d"...)."""
    return {g: schedule(state, g).interval_days for g in QUALITY}  # type: ignore[arg-type]


# --------------------------------------------------------------------------- DB layer
def add_to_srs(card_id: str) -> bool:
    """Put a card into the review queue. Returns False if it was already there."""
    with db.tx() as c:
        cur = c.execute(
            "INSERT OR IGNORE INTO srs(card_id, due, added_at) VALUES (?, ?, ?)",
            (card_id, db.today(), db.now()),
        )
        return cur.rowcount == 1


def remove_from_srs(card_id: str) -> None:
    with db.tx() as c:
        c.execute("DELETE FROM srs WHERE card_id=?", (card_id,))


def state_of(card_id: str) -> CardState | None:
    row = db.get_conn().execute("SELECT * FROM srs WHERE card_id=?", (card_id,)).fetchone()
    if not row:
        return None
    return CardState(row["ease"], row["interval_days"], row["reps"], row["lapses"])


def review(card_id: str, grade: Grade, today: date | None = None) -> CardState:
    today = today or date.today()
    state = state_of(card_id)
    if state is None:
        add_to_srs(card_id)
        state = CardState()
    new = schedule(state, grade)
    due = today + timedelta(days=new.interval_days)
    with db.tx() as c:
        c.execute(
            "UPDATE srs SET ease=?, interval_days=?, reps=?, lapses=?, due=?, last_review=? WHERE card_id=?",
            (new.ease, new.interval_days, new.reps, new.lapses, due.isoformat(), db.now(), card_id),
        )
        c.execute("INSERT INTO reviews(card_id, grade, ts) VALUES (?,?,?)", (card_id, grade, db.now()))
    db.log_activity("review")
    return new


def due_ids(today: date | None = None, limit: int = 200) -> list[str]:
    today = today or date.today()
    rows = db.get_conn().execute(
        "SELECT card_id FROM srs WHERE due <= ? ORDER BY reps = 0, due, added_at LIMIT ?",
        (today.isoformat(), limit),
    ).fetchall()
    return [r["card_id"] for r in rows]


def stats(today: date | None = None) -> dict:
    today = today or date.today()
    c = db.get_conn()
    total = c.execute("SELECT COUNT(*) FROM srs").fetchone()[0]
    due = c.execute("SELECT COUNT(*) FROM srs WHERE due <= ?", (today.isoformat(),)).fetchone()[0]
    new = c.execute("SELECT COUNT(*) FROM srs WHERE reps = 0").fetchone()[0]
    mature = c.execute("SELECT COUNT(*) FROM srs WHERE interval_days >= 21").fetchone()[0]
    return {"total": total, "due": due, "new": new, "mature": mature}
