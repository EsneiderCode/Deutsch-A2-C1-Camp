"""Daily session (~20–30 min): due flashcards + a drill on your weakest point + a reading fragment."""

from __future__ import annotations

import json
import random
from datetime import date, timedelta

from deutsch_hub import db, diagnostic, reader, srs
from deutsch_hub.content.loader import get_content

MAX_CARDS = 40
DRILL_SIZE = 5
FRAGMENT_WORDS = 220
LEVELS = ["A1", "A2", "B1", "B2", "C1"]


def lesson_accuracy() -> dict[str, tuple[int, int]]:
    rows = db.get_conn().execute(
        "SELECT lesson_id, SUM(correct) AS ok, COUNT(*) AS n FROM exercise_attempts GROUP BY lesson_id"
    ).fetchall()
    return {r["lesson_id"]: (r["ok"], r["n"]) for r in rows}


def weakest_lesson() -> tuple[str, str] | None:
    """(lesson_id, reason). Priority: diagnostic plan → lowest accuracy → first unfinished lesson."""
    content = get_content()
    acc = lesson_accuracy()
    latest = diagnostic.latest()
    if latest:
        for p in latest.get("plan", []):
            lid = p.get("lesson_id")
            if lid in content.lessons:
                ok, n = acc.get(lid, (0, 0))
                if n < 10 or ok / n < 0.85:
                    return lid, f"Diagnóstico: {p['reason']}"
    scored = [(ok / n, lid) for lid, (ok, n) in acc.items() if n >= 3 and lid in content.lessons]
    if scored:
        pct, lid = min(scored)
        if pct < 0.9:
            return lid, f"Aciertas el {round(pct * 100)} % en esta lección"
    for m in content.roadmap.levels:
        for mid in m.modules:
            for lid in content.modules[mid].lessons:
                if lid not in acc:
                    return lid, "Siguiente lección de tu ruta"
    if acc:
        lid = random.Random(date.today().isoformat()).choice(sorted(acc))
        return lid, "Repaso de mantenimiento"
    return None


def drill_exercises(lesson_id: str) -> list[dict]:
    from deutsch_hub.main import _public_exercise  # reuse the public (answer-free) shape

    content = get_content()
    ll = content.lessons[lesson_id]
    stats = {
        r["exercise_id"]: (r["ok"], r["n"])
        for r in db.get_conn().execute(
            "SELECT exercise_id, SUM(correct) AS ok, COUNT(*) AS n FROM exercise_attempts WHERE lesson_id=? GROUP BY exercise_id",
            (lesson_id,),
        ).fetchall()
    }
    rnd = random.Random(f"{date.today()}-{lesson_id}")
    exs = list(ll.lesson.exercises)
    rnd.shuffle(exs)
    # Never-tried and failed ones first.
    exs.sort(key=lambda e: (stats.get(e.id, (0, 0))[0] / stats[e.id][1]) if e.id in stats else -1)
    return [{**_public_exercise(e), "lesson_id": lesson_id} for e in exs[:DRILL_SIZE]]


def user_level() -> str:
    latest = diagnostic.latest()
    content = get_content()
    done_levels = []
    for lvl in content.roadmap.levels:
        lessons = [lid for mid in lvl.modules for lid in content.modules[mid].lessons]
        if not lessons:
            continue
        solved = sum(1 for lid in lessons if lesson_done(lid))
        if solved / len(lessons) >= 0.8:
            done_levels.append(lvl.level)
    if done_levels:
        nxt = LEVELS.index(done_levels[-1]) + 1
        return LEVELS[min(nxt, len(LEVELS) - 1)]
    if latest and latest.get("pct", 0) >= 85:
        return "B1"
    return "A2"


def lesson_done(lesson_id: str) -> bool:
    from deutsch_hub.main import lesson_progress

    return lesson_progress(lesson_id)["completed"]


def reading_fragment(level: str) -> dict | None:
    docs = [d for d in reader.library() if d["level"] in (level, LEVELS[max(0, LEVELS.index(level) - 1)])]
    if not docs:
        docs = reader.library()
    # Continue an unfinished text first, else the best-known text of the level.
    best = None
    for d in docs:
        pos = reader.reading_position(d["id"])
        if not pos["finished"] and (pos["part"] or pos["paragraph"]):
            best = d
            break
    if not best:
        unfinished = [d for d in docs if not reader.reading_position(d["id"])["finished"]] or docs
        best = max(unfinished, key=lambda d: (d["level"] == level, d["known_pct"]))
    doc = reader.get_doc(best["id"])
    if not doc:
        return None
    pos = reader.reading_position(best["id"])
    part, start = pos["part"], pos["paragraph"]
    if pos["finished"]:
        part, start = 0, 0
    paras = doc["parts"][part]["paragraphs"]
    if start >= len(paras):
        part, start = (part + 1) % len(doc["parts"]), 0
        paras = doc["parts"][part]["paragraphs"]
    end, words = start, 0
    while end < len(paras) and (words < FRAGMENT_WORDS or end == start):
        words += len(paras[end].split())
        end += 1
    return {
        "text_id": doc["id"],
        "title": doc["title"],
        "level": doc["level"],
        "part": part,
        "part_title": doc["parts"][part]["title"],
        "from": start,
        "to": end,
        "words": words,
        "preview": paras[start][:220],
    }


def done_steps(day: str | None = None) -> dict[str, dict]:
    day = day or db.today()
    rows = db.get_conn().execute("SELECT step, data, ts FROM daily_log WHERE day=?", (day,)).fetchall()
    return {r["step"]: {"ts": r["ts"], **(json.loads(r["data"]) if r["data"] else {})} for r in rows}


def mark_step(step: str, data: dict | None = None) -> None:
    with db.tx() as c:
        c.execute(
            "INSERT INTO daily_log(day, step, data, ts) VALUES (?,?,?,?) ON CONFLICT(day, step) DO UPDATE SET data=excluded.data, ts=excluded.ts",
            (db.today(), step, json.dumps(data or {}), db.now()),
        )
    db.log_activity(f"daily_{step}")


def plan() -> dict:
    stats = srs.stats()
    due = min(stats["due"], MAX_CARDS)
    steps_done = done_steps()
    weak = weakest_lesson()
    drill = drill_exercises(weak[0]) if weak else []
    level = user_level()
    frag = reading_fragment(level)
    cards_done = "cards" in steps_done or due == 0
    minutes = round(due * 0.25 + (len(drill) * 1.2 if "drill" not in steps_done else 0) + (frag["words"] / 60 if frag and "reading" not in steps_done else 0))
    return {
        "date": db.today(),
        "level": level,
        "cards": {"due": due, "done": cards_done},
        "drill": {
            "lesson_id": weak[0] if weak else None,
            "lesson_title": get_content().lessons[weak[0]].lesson.title if weak else None,
            "reason": weak[1] if weak else None,
            "exercises": drill,
            "done": "drill" in steps_done,
        },
        "reading": {**(frag or {}), "done": "reading" in steps_done} if frag else None,
        "minutes": max(minutes, 5),
        "complete": cards_done and "drill" in steps_done and "reading" in steps_done,
    }


# --------------------------------------------------------------------------- history
def streak(days: set[str]) -> int:
    n, d = 0, date.today()
    if d.isoformat() not in days:
        d -= timedelta(days=1)
    while d.isoformat() in days:
        n += 1
        d -= timedelta(days=1)
    return n


def best_streak(days: set[str]) -> int:
    best = cur = 0
    prev = None
    for d in sorted(date.fromisoformat(x) for x in days):
        cur = cur + 1 if prev and d - prev == timedelta(days=1) else 1
        best = max(best, cur)
        prev = d
    return best


def history() -> dict:
    conn = db.get_conn()
    rows = conn.execute("SELECT day, kind, count FROM activity WHERE day >= ? ORDER BY day", ((date.today() - timedelta(days=370)).isoformat(),)).fetchall()
    per_day: dict[str, dict[str, int]] = {}
    for r in rows:
        per_day.setdefault(r["day"], {})[r["kind"]] = r["count"]
    days = set(per_day)
    totals = {
        "reviews": conn.execute("SELECT COUNT(*) FROM reviews").fetchone()[0],
        "exercises": conn.execute("SELECT COUNT(*) FROM exercise_attempts").fetchone()[0],
        "exercises_correct": conn.execute("SELECT COUNT(*) FROM exercise_attempts WHERE correct=1").fetchone()[0],
        "writings": conn.execute("SELECT COUNT(*) FROM writing_submissions").fetchone()[0],
        "texts_finished": conn.execute("SELECT COUNT(*) FROM reading_progress WHERE finished=1").fetchone()[0],
        "known_words": conn.execute("SELECT COUNT(*) FROM known_words WHERE status='known'").fetchone()[0],
        "daily_complete": conn.execute(
            "SELECT COUNT(*) FROM (SELECT day FROM daily_log GROUP BY day HAVING COUNT(DISTINCT step) >= 3)"
        ).fetchone()[0],
    }
    diags = [
        {"ts": r["ts"], **{k: v for k, v in json.loads(r["result"]).items() if k in ("score", "total", "pct")}}
        for r in conn.execute("SELECT result, ts FROM diagnostic_results ORDER BY id DESC LIMIT 10").fetchall()
    ]
    recent = conn.execute(
        "SELECT substr(ts, 1, 10) AS day, grade, COUNT(*) AS n FROM reviews GROUP BY day, grade ORDER BY day DESC LIMIT 120"
    ).fetchall()
    return {
        "days": [{"day": d, "total": sum(v.values()), "kinds": v} for d, v in sorted(per_day.items())],
        "streak": streak(days),
        "best_streak": best_streak(days),
        "active_days": len(days),
        "totals": totals,
        "diagnostics": diags,
        "review_grades": [dict(r) for r in recent],
        "srs": srs.stats(),
    }
