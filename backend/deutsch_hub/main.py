"""FastAPI app: JSON API under /api + the built React app on /."""

from __future__ import annotations

import tempfile
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from deutsch_hub import anki, cards, checking, config, db, diagnostic, reader, srs
from deutsch_hub.content.loader import get_content
from deutsch_hub.content.schemas import ChoiceExercise, GapExercise, OrderExercise, TransformExercise

app = FastAPI(title="Deutsch Hub", version="0.1.0")
VIEWS = ("grammar", "cheatsheet", "practice", "flashcards", "redemittel")


def _404(what: str):
    raise HTTPException(status_code=404, detail=f"{what} no encontrado")


# --------------------------------------------------------------------------- progress helpers
def _solved_exercises(lesson_id: str) -> set[str]:
    rows = db.get_conn().execute(
        "SELECT DISTINCT exercise_id FROM exercise_attempts WHERE lesson_id=? AND correct=1", (lesson_id,)
    ).fetchall()
    return {r["exercise_id"] for r in rows}


def _views_done(lesson_id: str) -> set[str]:
    rows = db.get_conn().execute("SELECT view FROM lesson_views WHERE lesson_id=?", (lesson_id,)).fetchall()
    return {r["view"] for r in rows}


def lesson_progress(lesson_id: str) -> dict:
    ll = get_content().lessons[lesson_id]
    solved = _solved_exercises(lesson_id)
    views = _views_done(lesson_id)
    n = len(ll.lesson.exercises)
    if len([e for e in ll.lesson.exercises if e.id in solved]) == n:
        views.add("practice")
    done = {"grammar", "practice"} <= views
    return {
        "views": sorted(views),
        "solved": sorted(solved),
        "exercises_total": n,
        "exercises_solved": len([e for e in ll.lesson.exercises if e.id in solved]),
        "completed": done,
    }


# --------------------------------------------------------------------------- roadmap & lessons
@app.get("/api/health")
def health():
    from deutsch_hub import nlp
    from deutsch_hub.dictionary import get_dictionary

    return {"ok": True, "nlp": nlp.model_name(), "dictionary": get_dictionary().source}


@app.get("/api/roadmap")
def roadmap():
    c = get_content()
    levels = []
    for lvl in c.roadmap.levels:
        modules = []
        for mid in lvl.modules:
            m = c.modules[mid]
            lessons = [
                {"id": lid, "title": c.lessons[lid].lesson.title, "summary": c.lessons[lid].lesson.summary, **lesson_progress(lid)}
                for lid in m.lessons
            ]
            modules.append(
                {
                    **m.model_dump(exclude={"lessons"}),
                    "lessons": lessons,
                    "done": sum(1 for x in lessons if x["completed"]),
                    "total": len(lessons),
                }
            )
        levels.append({**lvl.model_dump(exclude={"modules"}), "modules": modules})
    return {"levels": levels, "diagnostic": diagnostic.latest()}


def _public_exercise(ex) -> dict:
    d = ex.model_dump()
    for k in ("answers", "answer", "solutions", "option_feedback", "explanation"):
        d.pop(k, None)
    if isinstance(ex, OrderExercise):
        # Shuffle deterministically so the solution order is never shown.
        import random

        toks = list(ex.tokens)
        random.Random(ex.id).shuffle(toks)
        if toks == list(ex.tokens) and len(toks) > 1:
            toks = toks[1:] + toks[:1]
        d["tokens"] = toks
    if isinstance(ex, GapExercise):
        d["gaps"] = ex.text.count("___")
    if isinstance(ex, ChoiceExercise):
        d["options"] = [ex.options[i] for i in diagnostic.permutation(ex)]
    return d


@app.get("/api/lessons/{lesson_id}")
def get_lesson(lesson_id: str):
    c = get_content()
    ll = c.lessons.get(lesson_id) or _404("Lección")
    lesson = ll.lesson
    module = c.modules[ll.module_id]
    idx = module.lessons.index(lesson_id)
    in_srs = {r["card_id"] for r in db.get_conn().execute("SELECT card_id FROM srs").fetchall()}
    return {
        "id": lesson.id,
        "title": lesson.title,
        "level": lesson.level,
        "summary": lesson.summary,
        "skills": lesson.skills,
        "module": {"id": module.id, "title": module.title},
        "prev": module.lessons[idx - 1] if idx > 0 else None,
        "next": module.lessons[idx + 1] if idx + 1 < len(module.lessons) else None,
        "grammar_md": ll.grammar_md,
        "cheatsheet_md": ll.cheatsheet_md,
        "exercises": [_public_exercise(e) for e in lesson.exercises],
        "cards": [{**cards.render(cd, f"lesson:{lesson.id}").to_dict(), "in_srs": cd.id in in_srs} for cd in lesson.cards],
        "redemittel": [r.model_dump() for r in lesson.redemittel],
        "progress": lesson_progress(lesson_id),
    }


class CheckIn(BaseModel):
    answer: str | int | list[str]


@app.post("/api/lessons/{lesson_id}/exercises/{exercise_id}/check")
def check_exercise(lesson_id: str, exercise_id: str, body: CheckIn):
    ll = get_content().lessons.get(lesson_id) or _404("Lección")
    ex = next((e for e in ll.lesson.exercises if e.id == exercise_id), None) or _404("Ejercicio")
    a = body.answer
    if isinstance(ex, GapExercise):
        res = checking.check_gap(a if isinstance(a, list) else [str(a)], ex.answers)
    elif isinstance(ex, ChoiceExercise):
        perm = diagnostic.permutation(ex)
        shown = int(a) if not isinstance(a, list) else -1
        res = checking.check_choice(perm[shown] if 0 <= shown < len(perm) else -1, ex.answer, ex.options, ex.option_feedback)
    elif isinstance(ex, OrderExercise):
        sentence = " ".join(a) if isinstance(a, list) else str(a)
        res = checking.check_sentence(sentence, ex.solutions)
        if not res.correct:
            # word order is about order, not capitalisation of the first chunk
            lowered = checking.check_sentence(sentence.lower(), [s.lower() for s in ex.solutions])
            if lowered.correct:
                res = checking.Result(True, ex.solutions, "¡Correcto!")
    elif isinstance(ex, TransformExercise):
        res = checking.check_sentence(str(a), ex.solutions)
    else:  # pragma: no cover
        raise HTTPException(400, "tipo desconocido")
    with db.tx() as conn:
        conn.execute(
            "INSERT INTO exercise_attempts(exercise_id, lesson_id, correct, given, ts) VALUES (?,?,?,?,?)",
            (exercise_id, lesson_id, int(res.correct), str(a), db.now()),
        )
    db.log_activity("exercise")
    return {
        "correct": res.correct,
        "feedback": res.feedback,
        "expected": res.expected,
        "details": res.details,
        "explanation": ex.explanation,
        "progress": lesson_progress(lesson_id),
    }


@app.post("/api/lessons/{lesson_id}/views/{view}")
def mark_view(lesson_id: str, view: str):
    if lesson_id not in get_content().lessons:
        _404("Lección")
    if view not in VIEWS:
        raise HTTPException(400, "vista desconocida")
    with db.tx() as c:
        c.execute("INSERT OR IGNORE INTO lesson_views(lesson_id, view, done_at) VALUES (?,?,?)", (lesson_id, view, db.now()))
    return lesson_progress(lesson_id)


@app.post("/api/lessons/{lesson_id}/cards/add-all")
def add_lesson_cards(lesson_id: str):
    ll = get_content().lessons.get(lesson_id) or _404("Lección")
    added = sum(srs.add_to_srs(c.id) for c in ll.lesson.cards)
    with db.tx() as c:
        c.execute("INSERT OR IGNORE INTO lesson_views(lesson_id, view, done_at) VALUES (?,?,?)", (lesson_id, "flashcards", db.now()))
    return {"added": added, "total": len(ll.lesson.cards)}


# --------------------------------------------------------------------------- diagnostic
@app.get("/api/diagnostic/{diag_id}")
def get_diagnostic(diag_id: str):
    d = get_content().diagnostics.get(diag_id) or _404("Diagnóstico")
    return {
        "id": d.id,
        "title": d.title,
        "intro": d.intro,
        "questions": [diagnostic.public_question(q) for q in d.questions],
        "latest": diagnostic.latest(diag_id),
    }


class DiagIn(BaseModel):
    answers: dict[str, int]


@app.post("/api/diagnostic/{diag_id}")
def submit_diagnostic(diag_id: str, body: DiagIn):
    c = get_content()
    d = c.diagnostics.get(diag_id) or _404("Diagnóstico")
    answers = diagnostic.to_original(d, body.answers)
    result = diagnostic.score(d, answers, c)
    diagnostic.save(diag_id, answers, result)
    return result


# --------------------------------------------------------------------------- reader
@app.get("/api/library")
def library():
    return {"texts": reader.library(), "sources": _sources()}


def _sources():
    s = get_content().sources
    return [x.model_dump() for x in s.sources] if s else []


@app.get("/api/library/{text_id}")
def library_text(text_id: str):
    return reader.text_payload(text_id) or _404("Texto")


@app.get("/api/lookup")
def lookup(word: str, lemma: str | None = None, pos: str | None = None, sep: str | None = None, text_id: str | None = None):
    return reader.lookup(word, lemma, pos, sep, text_id)


class WordStatusIn(BaseModel):
    lemma: str
    status: Literal["known", "ignored"] | None


@app.post("/api/words/status")
def word_status(body: WordStatusIn):
    reader.set_word_status(body.lemma, body.status)
    return {"ok": True}


@app.get("/library-files/{text_id}/{path:path}")
def library_file(text_id: str, path: str):
    folder = get_content().text_dirs.get(text_id) or _404("Texto")
    target = (folder / path).resolve()
    if folder.resolve() not in target.parents or not target.is_file():
        _404("Archivo")
    return FileResponse(target)


# --------------------------------------------------------------------------- cards & review
class NewCardIn(BaseModel):
    deck: Literal["vocab", "verbs", "grammar", "redemittel", "false_friends", "errors"] = "vocab"
    kind: Literal["noun", "verb", "adjective", "word", "phrase", "rule", "false_friend", "error"]
    lemma: str | None = None
    gender: Literal["m", "f", "n", "pl"] | None = None
    plural: str | None = None
    es: str | None = None
    front: str | None = None
    back: str | None = None
    praeteritum: str | None = None
    partizip2: str | None = None
    auxiliary: Literal["haben", "sein", "haben/sein"] | None = None
    separable: bool = False
    preposition: str | None = None
    note: str | None = None
    context_de: str | None = None
    text_id: str | None = None


@app.post("/api/cards")
def create_card(body: NewCardIn):
    fields = body.model_dump(exclude={"context_de", "text_id", "praeteritum", "partizip2", "auxiliary", "separable", "preposition"}, exclude_none=True)
    if body.kind == "verb":
        if not (body.praeteritum and body.partizip2 and body.auxiliary):
            # Not enough forms for a full verb card → keep it as a plain word card.
            fields["kind"] = "word"
            if body.separable:
                fields["note"] = ((body.note or "") + " Verbo separable.").strip()
        else:
            fields["deck"] = "verbs"
            fields["verb"] = {
                "praeteritum": body.praeteritum,
                "partizip2": body.partizip2,
                "auxiliary": body.auxiliary,
                "separable": body.separable,
                "preposition": body.preposition,
            }
    if body.kind == "noun" and not body.plural:
        fields["plural"] = "—"
    try:
        view = cards.create_user_card(fields, body.context_de, body.text_id)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    srs.add_to_srs(view.id)
    db.log_activity("card_added")
    return view.to_dict()


@app.get("/api/cards")
def list_cards(deck: str | None = None):
    rows = {r["card_id"]: dict(r) for r in db.get_conn().execute("SELECT * FROM srs").fetchall()}
    out = []
    for cid, c in cards.all_cards().items():
        if deck and c.deck != deck:
            continue
        s = rows.get(cid)
        out.append({**c.to_dict(), "in_srs": bool(s), "due": s["due"] if s else None, "interval": s["interval_days"] if s else None})
    return {"cards": out, "stats": srs.stats(), "decks": cards.DECK_TITLES}


@app.post("/api/cards/{card_id}/srs")
def card_to_srs(card_id: str):
    if card_id not in cards.all_cards():
        _404("Tarjeta")
    return {"added": srs.add_to_srs(card_id)}


@app.delete("/api/cards/{card_id}/srs")
def card_out_of_srs(card_id: str):
    srs.remove_from_srs(card_id)
    return {"ok": True}


@app.delete("/api/cards/{card_id}")
def delete_card(card_id: str):
    if not card_id.startswith("u-"):
        raise HTTPException(400, "Solo se pueden borrar tarjetas creadas por ti")
    cards.delete_user_card(card_id)
    return {"ok": True}


@app.get("/api/review/due")
def review_due(limit: int = 50):
    allc = cards.all_cards()
    out = []
    for cid in srs.due_ids(limit=limit * 2):
        c = allc.get(cid)
        if not c:
            continue
        st = srs.state_of(cid) or srs.CardState()
        out.append({**c.to_dict(), "intervals": srs.next_intervals(st), "is_new": st.reps == 0})
        if len(out) >= limit:
            break
    return {"cards": out, "stats": srs.stats()}


class ReviewIn(BaseModel):
    grade: Literal["again", "hard", "good", "easy"]


@app.post("/api/review/{card_id}")
def review_card(card_id: str, body: ReviewIn):
    st = srs.review(card_id, body.grade)
    return {"interval": st.interval_days, "ease": st.ease, "stats": srs.stats()}


# --------------------------------------------------------------------------- anki
def _export_set(scope: str) -> list[cards.CardView]:
    allc = cards.all_cards()
    if scope == "all":
        return list(allc.values())
    ids = [r["card_id"] for r in db.get_conn().execute("SELECT card_id FROM srs ORDER BY added_at").fetchall()]
    return [allc[i] for i in ids if i in allc]


@app.get("/api/anki/export")
def anki_export(format: Literal["csv", "apkg"] = "csv", scope: Literal["srs", "all"] = "srs"):
    items = _export_set(scope)
    if format == "csv":
        return PlainTextResponse(
            anki.export_csv(items),
            media_type="text/tab-separated-values; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="deutsch-hub.txt"'},
        )
    with tempfile.TemporaryDirectory() as d:
        p = anki.export_apkg(items, Path(d) / "deutsch-hub.apkg")
        blob = p.read_bytes()
    return Response(blob, media_type="application/octet-stream", headers={"Content-Disposition": 'attachment; filename="deutsch-hub.apkg"'})


@app.post("/api/anki/import")
async def anki_import(file: UploadFile = File(...), deck: str = Form("vocab")):
    if deck not in cards.DECK_TITLES:
        raise HTTPException(400, "mazo desconocido")
    blob = await file.read()
    name = (file.filename or "").lower()
    try:
        pairs = anki.parse_apkg(blob) if name.endswith((".apkg", ".colpkg")) else anki.parse_csv(blob.decode("utf-8-sig"))
    except (ValueError, UnicodeDecodeError) as e:
        raise HTTPException(400, f"No pude leer el archivo: {e}") from e
    existing = {(c.front, c.back) for c in cards.user_cards()}
    n = 0
    for front, back in pairs:
        if (front, back) in existing:
            continue
        view = cards.create_user_card({"deck": deck, "kind": "phrase", "front": front, "back": back, "lemma": front[:40]})
        srs.add_to_srs(view.id)
        n += 1
    return {"imported": n, "skipped": len(pairs) - n}


# --------------------------------------------------------------------------- stats & settings
@app.get("/api/stats")
def stats():
    conn = db.get_conn()
    days = {r["day"] for r in conn.execute("SELECT DISTINCT day FROM activity").fetchall()}
    streak, d = 0, date.today()
    if d.isoformat() not in days:
        d -= timedelta(days=1)
    while d.isoformat() in days:
        streak += 1
        d -= timedelta(days=1)
    heat = conn.execute("SELECT day, SUM(count) AS n FROM activity GROUP BY day ORDER BY day DESC LIMIT 120").fetchall()
    return {"srs": srs.stats(), "streak": streak, "activity": [dict(r) for r in heat]}


DEFAULT_SETTINGS = {
    "gender_colors": {"m": "#60a5fa", "f": "#f87171", "n": "#4ade80", "pl": "#c084fc"},
    "color_genders": True,
    "highlight_studying": True,
    "tts_rate": 0.9,
    "tts_voice": None,
}


@app.get("/api/settings")
def get_settings():
    return {**DEFAULT_SETTINGS, **(db.get_setting("user", {}) or {})}


@app.put("/api/settings")
def put_settings(body: dict):
    merged = {**get_settings(), **{k: v for k, v in body.items() if k in DEFAULT_SETTINGS}}
    db.set_setting("user", merged)
    return merged


# --------------------------------------------------------------------------- frontend
if config.FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=config.FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        if full_path.startswith("api/"):
            _404("Ruta")
        f = (config.FRONTEND_DIST / full_path).resolve()
        if full_path and f.is_file() and config.FRONTEND_DIST.resolve() in f.parents:
            return FileResponse(f)
        return FileResponse(config.FRONTEND_DIST / "index.html")


def run() -> None:
    import uvicorn

    config.load_dotenv()
    uvicorn.run("deutsch_hub.main:app", host=config.HOST, port=config.PORT, reload=False)
