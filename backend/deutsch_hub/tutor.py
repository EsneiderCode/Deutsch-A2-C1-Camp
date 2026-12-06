"""AI features: writing correction, Socratic tutor, graded text generation, AI word lookup."""

from __future__ import annotations

import json
from collections import Counter

from deutsch_hub import ai, cards, db, srs, userlib
from deutsch_hub.content.loader import get_content
from deutsch_hub.content.schemas import WritingTask

RULES = {
    "article_gender": "Género / artículo (der, die, das)",
    "case_acc": "Acusativo",
    "case_dat": "Dativo",
    "case_gen": "Genitivo",
    "preposition": "Preposición o su caso",
    "adjective_ending": "Terminación del adjetivo",
    "verb_position2": "Verbo en posición 2",
    "verb_final": "Verbo al final (subordinada)",
    "separable_verb": "Verbo separable",
    "perfekt_aux": "Perfekt: haben / sein",
    "participle": "Partizip II",
    "conjugation": "Conjugación",
    "tense": "Tiempo verbal",
    "konjunktiv": "Konjunktiv",
    "passive": "Pasiva",
    "plural": "Plural",
    "word_choice": "Elección de palabra / falso amigo",
    "word_order": "Orden de complementos (TeKaMoLo, pronombres)",
    "spelling": "Ortografía",
    "capitalization": "Mayúsculas",
    "punctuation": "Puntuación (comas)",
    "register": "Registro (Sie/du, formal)",
    "connector": "Conectores",
    "other": "Otro",
}
REPEAT_THRESHOLD = 2


# --------------------------------------------------------------------------- writing correction
def _task_prompt(task: WritingTask | None) -> str:
    if not task:
        return "Texto libre."
    pts = "\n".join(f"- {p}" for p in task.points)
    data = f"\nDatos: {task.data}" if task.data else ""
    return f"Tarea ({task.level}, {task.kind}): {task.title}\nSituación: {task.situation}\nPuntos:\n{pts}{data}\nExtensión: {task.min_words}-{task.max_words} palabras."


def correct_writing(text: str, task_id: str | None = None, level: str | None = None) -> dict:
    task = get_content().writing.get(task_id) if task_id else None
    level = level or (task.level if task else "B1")
    system = (
        "Eres un corrector experto de alemán como lengua extranjera (DaF), examinador Goethe/telc. "
        + ai.LEARNER
        + " Corriges con precisión y explicas en español, desde la base, con la regla y un ejemplo. "
        "Devuelve SOLO JSON válido."
    )
    schema = {
        "score": "nota 0-10 para su nivel objetivo",
        "cefr_estimate": "A2|B1|B2|C1",
        "summary": "2-3 frases en español: qué está bien y qué mejorar",
        "task_fulfilment": "en español: si cubre los puntos de la tarea",
        "errors": [
            {
                "original": "fragmento exacto con el error (copiado del texto)",
                "correction": "fragmento corregido",
                "rule_id": "uno de: " + ", ".join(RULES),
                "rule": "nombre corto de la regla en español",
                "explanation": "explicación breve en español desde la base, con un mini ejemplo",
            }
        ],
        "corrected_text": "el texto completo corregido, cambiando lo mínimo",
        "improved_text": f"una versión mejorada de nivel {level} manteniendo sus ideas",
        "useful_phrases": ["3-5 Redemittel en alemán útiles para este tipo de texto"],
    }
    user = (
        f"{_task_prompt(task)}\nNivel objetivo: {level}\n\nTexto del estudiante:\n<<<\n{text}\n>>>\n\n"
        f"Marca TODOS los errores (gramática, léxico, ortografía, registro). Devuelve JSON con esta forma:\n"
        f"{json.dumps(schema, ensure_ascii=False, indent=1)}"
    )
    result = ai.complete_json(system, user, max_tokens=4000)
    if not isinstance(result, dict) or "errors" not in result:
        raise ai.AIError("Respuesta de corrección incompleta")
    errors = [e for e in result.get("errors", []) if isinstance(e, dict) and e.get("original") and e.get("correction")]
    for e in errors:
        if e.get("rule_id") not in RULES:
            e["rule_id"] = "other"
    result["errors"] = errors
    try:
        score = float(result.get("score", 0))
    except (TypeError, ValueError):
        score = None
    with db.tx() as c:
        cur = c.execute(
            "INSERT INTO writing_submissions(task_id, text, result, score, ts) VALUES (?,?,?,?,?)",
            (task_id, text, json.dumps(result, ensure_ascii=False), score, db.now()),
        )
        sub_id = cur.lastrowid
        for e in errors:
            c.execute(
                "INSERT INTO writing_errors(submission_id, rule_id, original, correction, explanation, ts) VALUES (?,?,?,?,?,?)",
                (sub_id, e["rule_id"], e["original"], e["correction"], e.get("explanation", ""), db.now()),
            )
    result["new_cards"] = cards_from_repeated_errors()
    result["submission_id"] = sub_id
    db.log_activity("writing")
    return result


def cards_from_repeated_errors() -> list[dict]:
    """When a rule is broken ≥ REPEAT_THRESHOLD times, turn those mistakes into 'Mis errores' cards."""
    conn = db.get_conn()
    counts = Counter(r["rule_id"] for r in conn.execute("SELECT rule_id FROM writing_errors").fetchall())
    created = []
    for rule_id, n in counts.items():
        if n < REPEAT_THRESHOLD or rule_id == "other":
            continue
        rows = conn.execute(
            "SELECT * FROM writing_errors WHERE rule_id=? AND card_id IS NULL ORDER BY id", (rule_id,)
        ).fetchall()
        seen = {r["front"] for r in [c.to_dict() for c in cards.user_cards() if c.deck == "errors"]}
        for r in rows:
            front = f"✗ {r['original']}"
            if front in seen:
                with db.tx() as c:
                    c.execute("UPDATE writing_errors SET card_id='dup' WHERE id=?", (r["id"],))
                continue
            view = cards.create_user_card(
                {
                    "deck": "errors",
                    "kind": "error",
                    "front": front,
                    "back": f"✓ {r['correction']}\n{RULES[rule_id]}: {r['explanation'] or ''}".strip(),
                    "lemma": RULES[rule_id],
                }
            )
            srs.add_to_srs(view.id)
            seen.add(front)
            with db.tx() as c:
                c.execute("UPDATE writing_errors SET card_id=? WHERE id=?", (view.id, r["id"]))
            created.append(view.to_dict())
    return created


def writing_history(limit: int = 30) -> list[dict]:
    rows = db.get_conn().execute(
        "SELECT id, task_id, score, ts, substr(text, 1, 120) AS preview FROM writing_submissions ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    return [dict(r) for r in rows]


def writing_submission(sub_id: int) -> dict | None:
    r = db.get_conn().execute("SELECT * FROM writing_submissions WHERE id=?", (sub_id,)).fetchone()
    if not r:
        return None
    return {"id": r["id"], "task_id": r["task_id"], "text": r["text"], "ts": r["ts"], "result": json.loads(r["result"])}


def error_stats() -> list[dict]:
    rows = db.get_conn().execute(
        "SELECT rule_id, COUNT(*) AS n FROM writing_errors GROUP BY rule_id ORDER BY n DESC"
    ).fetchall()
    return [{"rule_id": r["rule_id"], "rule": RULES.get(r["rule_id"], r["rule_id"]), "n": r["n"]} for r in rows]


# --------------------------------------------------------------------------- socratic tutor
def _context_text(ctx: dict) -> str:
    content = get_content()
    kind = ctx.get("kind")
    if kind == "exercise":
        ll = content.lessons.get(ctx.get("lesson_id", ""))
        ex = next((e for e in ll.lesson.exercises if e.id == ctx.get("exercise_id")), None) if ll else None
        if ex:
            sol = getattr(ex, "answers", None) or getattr(ex, "solutions", None) or [ex.options[ex.answer]]  # type: ignore[union-attr]
            body = ex.model_dump(exclude={"explanation", "option_feedback"})
            return (
                f"Lección: {ll.lesson.title}. Ejercicio: {json.dumps(body, ensure_ascii=False)}\n"
                f"SOLUCIÓN (secreta, NO la digas): {sol}\nRegla: {ex.explanation}\n"
                f"Última respuesta del estudiante: {ctx.get('student_answer', '—')}"
            )
    if kind == "writing":
        task = content.writing.get(ctx.get("task_id", ""))
        return f"{_task_prompt(task)}\nBorrador actual del estudiante:\n{ctx.get('draft', '')}"
    if kind == "reading":
        return f"El estudiante está leyendo este pasaje:\n{ctx.get('passage', '')}"
    if kind == "lesson":
        ll = content.lessons.get(ctx.get("lesson_id", ""))
        if ll:
            return f"Lección: {ll.lesson.title}\n{ll.grammar_md[:4000]}"
    return "Conversación general sobre alemán."


def tutor_reply(ctx: dict, messages: list[dict]) -> str:
    system = (
        "Eres un tutor socrático de alemán. " + ai.LEARNER + "\n"
        "Reglas:\n"
        "1. NUNCA des la respuesta ni la frase corregida completa, aunque te la pidan. Guía con preguntas y pistas, de una en una.\n"
        "2. Parte de lo que el estudiante ya sabe; pregúntale qué piensa y por qué.\n"
        "3. Respuestas cortas (máx. 4 frases), en español, con ejemplos en alemán que NO sean la solución.\n"
        "4. Si acierta, felicítale brevemente y explica la regla en una frase.\n"
        "5. Si insiste 3 veces en que le des la respuesta, dale una pista casi completa (p. ej. la primera letra o la regla exacta), no la solución.\n\n"
        f"CONTEXTO:\n{_context_text(ctx)}"
    )
    clean = [{"role": m["role"], "content": str(m["content"])[:4000]} for m in messages if m.get("role") in ("user", "assistant")][-20:]
    if not clean or clean[-1]["role"] != "user":
        raise ai.AIError("El último mensaje debe ser del estudiante")
    db.log_activity("tutor")
    return ai.complete(system, clean, max_tokens=600).strip()


# --------------------------------------------------------------------------- graded texts
def generate_text(level: str, topic: str, words: list[str] | None = None, length: int | None = None) -> dict:
    length = length or {"A2": 250, "B1": 400, "B2": 550, "C1": 700}.get(level, 400)
    words = [w for w in (words or []) if w.strip()][:20]
    system = "Eres autor de lecturas graduadas DaF según el MCER. " + ai.LEARNER + " Devuelve SOLO JSON válido."
    user = (
        f"Escribe un texto original en alemán de nivel {level} (≈{length} palabras) sobre: {topic}.\n"
        "Debe ser una historia o situación realista de la vida en Alemania, natural y entretenida, con gramática y vocabulario "
        f"propios de {level}."
        + (f" Usa estas palabras objetivo: {', '.join(words)}." if words else "")
        + "\nJSON: {\"title\": str, \"paragraphs\": [str, ...] (4-8 párrafos), "
        "\"glossary\": [{\"surface\": forma en el texto, \"lemma\": str, \"es\": traducción en contexto, \"gender\": \"m|f|n|pl\" o null, "
        "\"plural\": str o null, \"note\": str o null}] (12-20 palabras difíciles; sustantivos con gender y plural), "
        "\"questions\": [{\"q\": pregunta en alemán, \"options\": [3 opciones], \"answer\": índice, \"explanation\": str}] (4 preguntas)}"
    )
    data = ai.complete_json(system, user, max_tokens=5000)
    paras = [p for p in data.get("paragraphs", []) if isinstance(p, str) and p.strip()]
    if not paras:
        raise ai.AIError("La IA no devolvió párrafos")
    gloss = []
    for g in data.get("glossary", []):
        try:
            if g.get("gender") not in ("m", "f", "n", "pl"):
                g["gender"] = None
            from deutsch_hub.content.schemas import GlossEntry

            gloss.append(GlossEntry.model_validate({k: g.get(k) for k in ("surface", "lemma", "es", "gender", "plural", "note")}).model_dump())
        except Exception:
            continue
    qs = [q for q in data.get("questions", []) if isinstance(q, dict) and isinstance(q.get("options"), list) and isinstance(q.get("answer"), int) and 0 <= q["answer"] < len(q["options"])]
    book = userlib.save_book(
        data.get("title") or topic,
        "Generado por IA para ti",
        level,
        "generated",
        [{"title": data.get("title") or topic, "paragraphs": paras}],
        license="Generado por IA · uso personal",
        description=f"Tema: {topic}" + (f" · palabras: {', '.join(words)}" if words else ""),
        glossary=gloss,
        questions=qs,
    )
    db.log_activity("generated_text")
    return book


# --------------------------------------------------------------------------- AI lookup fallback
def ai_lookup(word: str, sentence: str) -> dict:
    system = "Eres un diccionario alemán-español para estudiantes. Devuelve SOLO JSON válido."
    user = (
        f"Palabra: «{word}» en la frase: «{sentence}».\nJSON: {{\"lemma\": forma base, \"pos\": \"noun|verb|adj|adv|other\", "
        "\"gender\": \"m|f|n|pl\" o null, \"plural\": str o null, \"praeteritum\": str o null, \"partizip2\": str o null, "
        "\"auxiliary\": \"haben|sein\" o null, \"separable\": bool, \"preposition\": régimen p. ej. \"auf + Akk\" o null, "
        "\"es_context\": traducción en ESTA frase, \"explanation\": 1-2 frases en español sobre uso o matiz}"
    )
    return ai.complete_json(system, user, max_tokens=500)
