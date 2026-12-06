"""`validate-content`: schemas + cross-file rules for /content.

Checks:
  * every YAML matches its Pydantic schema (incl. each exercise has a solution,
    each noun card has article + plural, each text has license + source_url)
  * IDs are unique across lessons, exercises, cards, texts, diagnostic questions
  * referenced files exist (grammar.md, cheatsheet.md, illustrations)
  * roadmap → modules → lessons references resolve
  * glossary nouns (capitalised lemma with gender) carry a plural
  * diagnostic skills that have a lesson are reachable for the reinforcement plan
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

from pydantic import ValidationError

from deutsch_hub import config
from deutsch_hub.content.loader import Content, ContentError, load_content


def cross_checks(c: Content) -> list[str]:
    errors: list[str] = []
    ids: Counter[str] = Counter()

    for lid, ll in c.lessons.items():
        ids[f"lesson:{lid}"] += 1
        for ex in ll.lesson.exercises:
            ids[f"exercise:{ex.id}"] += 1
    for _, card in c.all_cards():
        ids[f"card:{card.id}"] += 1
    for tid in c.texts:
        ids[f"text:{tid}"] += 1
    for d in c.diagnostics.values():
        for q in d.questions:
            ids[f"question:{q.id}"] += 1
    errors += [f"ID duplicado: {k}" for k, n in ids.items() if n > 1]

    for lvl in c.roadmap.levels:
        for mid in lvl.modules:
            if mid not in c.modules:
                errors.append(f"roadmap.yaml: el módulo '{mid}' ({lvl.level}) no existe")

    for tid, t in c.texts.items():
        folder = c.text_dirs[tid]
        for ill in t.illustrations:
            if ill.after_paragraph >= len(t.paragraphs):
                errors.append(f"{tid}: ilustración {ill.file} después de un párrafo que no existe")
            if not (folder / ill.file).exists() and not ill.download_url:
                errors.append(f"{tid}: falta la imagen {ill.file} y no tiene download_url")
        for g in t.glossary:
            if g.gender and g.gender != "pl" and not g.plural:
                errors.append(f"{tid}: glosario '{g.lemma}' es sustantivo y le falta el plural")
        for q in t.questions:
            if not 0 <= q.answer < len(q.options):
                errors.append(f"{tid}: pregunta '{q.q[:30]}' con respuesta fuera de rango")

    return errors


def warnings(c: Content) -> list[str]:
    out = []
    for tid, t in c.texts.items():
        for ill in t.illustrations:
            if not (c.text_dirs[tid] / ill.file).exists():
                out.append(f"{tid}: imagen {ill.file} aún no descargada (ejecuta `make images`)")
    return out


def validate(root: Path | None = None) -> list[str]:
    try:
        content = load_content(root)
    except (ContentError, ValidationError, FileNotFoundError) as e:
        return [str(e)]
    return cross_checks(content)


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else config.CONTENT_DIR
    errors = validate(root)
    if errors:
        print(f"✗ {len(errors)} problema(s) en {root}:")
        for e in errors:
            print("  -", e)
        return 1
    c = load_content(root)
    for w in warnings(c):
        print("  ⚠", w)
    n_ex = sum(len(ll.lesson.exercises) for ll in c.lessons.values())
    print(
        f"✓ contenido válido: {len(c.modules)} módulos, {len(c.lessons)} lecciones, {n_ex} ejercicios, "
        f"{len(c.all_cards())} tarjetas, {len(c.texts)} textos, "
        f"{sum(len(d.questions) for d in c.diagnostics.values())} preguntas de diagnóstico"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
