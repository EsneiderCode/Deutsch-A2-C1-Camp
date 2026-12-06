"""Score the A1–A2 diagnostic and turn weak skills into a reinforcement plan."""

from __future__ import annotations

import json
from collections import defaultdict

from deutsch_hub import db
from deutsch_hub.content.loader import Content
from deutsch_hub.content.schemas import Diagnostic

SKILL_NAMES = {
    "articles": "Artículos y género (der/die/das)",
    "cases_nom_acc": "Nominativo y acusativo",
    "cases_dat": "Dativo",
    "prepositions": "Preposiciones y su caso",
    "separable_verbs": "Verbos separables",
    "perfekt": "Perfekt (pasado conversacional)",
    "word_order": "Orden de la frase (verbo en posición 2, subordinadas)",
    "modal_verbs": "Verbos modales",
    "adjective_endings": "Terminaciones de adjetivos",
    "subordinate_clauses": "Oraciones subordinadas",
    "relative_clauses": "Oraciones de relativo",
    "praeteritum": "Präteritum",
    "konjunktiv2": "Konjunktiv II",
    "passive": "Voz pasiva",
    "connectors": "Conectores",
    "nominalization": "Nominalización y genitivo",
    "verbs_prepositions": "Verbos con preposición",
    "konjunktiv1": "Konjunktiv I y estilo indirecto",
    "participle_attributes": "Participios como atributo",
    "funktionsverbgefuege": "Funktionsverbgefüge",
    "modal_subjective": "Modales de suposición",
}


def permutation(q) -> list[int]:
    """Stable shuffle of the options so the right answer is not always in the same slot.
    der/die/das keeps its natural order."""
    import random

    order = list(range(len(q.options)))
    if {o.lower() for o in q.options} != {"der", "die", "das"}:
        random.Random(f"dh-{q.id}").shuffle(order)
    return order


def public_question(q) -> dict:
    perm = permutation(q)
    return {"id": q.id, "skill": q.skill, "prompt": q.prompt, "text": q.text, "options": [q.options[i] for i in perm]}


def to_original(diag: Diagnostic, shown: dict[str, int]) -> dict[str, int]:
    """Map indices as displayed back to indices in the YAML."""
    out = {}
    for q in diag.questions:
        if q.id in shown and 0 <= shown[q.id] < len(q.options):
            out[q.id] = permutation(q)[shown[q.id]]
    return out


def score(diag: Diagnostic, answers: dict[str, int], content: Content) -> dict:
    per: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    review = []
    for q in diag.questions:
        given = answers.get(q.id)
        ok = given == q.answer
        per[q.skill][1] += 1
        per[q.skill][0] += int(ok)
        if not ok:
            review.append(
                {
                    "id": q.id,
                    "prompt": q.prompt,
                    "text": q.text,
                    "given": q.options[given] if given is not None and 0 <= given < len(q.options) else None,
                    "correct": q.options[q.answer],
                    "explanation": q.explanation,
                    "skill": q.skill,
                }
            )
    skills = []
    for skill, (ok, total) in per.items():
        pct = ok / total
        skills.append(
            {
                "skill": skill,
                "name": SKILL_NAMES.get(skill, skill),
                "correct": ok,
                "total": total,
                "pct": round(pct * 100),
                "weak": pct < diag.pass_threshold,
                "lessons": content.lessons_for_skill(skill),
            }
        )
    skills.sort(key=lambda s: s["pct"])
    plan = []
    for s in skills:
        if not s["weak"]:
            continue
        if s["lessons"]:
            for lid in s["lessons"]:
                if lid not in [p["lesson_id"] for p in plan]:
                    plan.append(
                        {
                            "lesson_id": lid,
                            "title": content.lessons[lid].lesson.title,
                            "module_id": content.lessons[lid].module_id,
                            "reason": s["name"],
                        }
                    )
        else:
            plan.append({"lesson_id": None, "title": s["name"], "module_id": None, "reason": "Sin lección específica todavía: practícalo con el tutor y la escritura"})
    total_ok = sum(s["correct"] for s in skills)
    total = sum(s["total"] for s in skills)
    return {
        "diagnostic_id": diag.id,
        "score": total_ok,
        "total": total,
        "pct": round(100 * total_ok / total) if total else 0,
        "skills": skills,
        "plan": plan,
        "review": review,
    }


def save(diag_id: str, answers: dict[str, int], result: dict) -> None:
    with db.tx() as c:
        c.execute(
            "INSERT INTO diagnostic_results(diagnostic_id, answers, result, ts) VALUES (?,?,?,?)",
            (diag_id, json.dumps(answers), json.dumps(result, ensure_ascii=False), db.now()),
        )
    db.log_activity("diagnostic")


def latest(diag_id: str | None = None) -> dict | None:
    q = "SELECT result, ts FROM diagnostic_results"
    args: tuple = ()
    if diag_id:
        q += " WHERE diagnostic_id=?"
        args = (diag_id,)
    row = db.get_conn().execute(q + " ORDER BY id DESC LIMIT 1", args).fetchone()
    if not row:
        return None
    return {**json.loads(row["result"]), "ts": row["ts"]}
