"""Extract a small starter dictionary (only the words used in /content) from data/dictionary.db.

    uv run --project backend python scripts/build_starter_dictionary.py

Output: content/dictionary/starter.jsonl (CC BY-SA 4.0, Wiktionary contributors via kaikki.org).
Lets the reader work right after cloning, before running `make dict`.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from deutsch_hub import config, nlp  # noqa: E402
from deutsch_hub.content.loader import load_content  # noqa: E402
from deutsch_hub.dictionary import COLUMNS  # noqa: E402


def main() -> int:
    if not config.DICT_PATH.exists():
        print("Primero construye el diccionario completo: make dict")
        return 1
    content = load_content()
    words: set[str] = set()
    for t in content.texts.values():
        for para in nlp.annotate_text(t.paragraphs, cache_key=t.id):
            for sent in para:
                for tok in sent:
                    if tok.get("w"):
                        words.update(x for x in (tok["t"], tok["t"].lower(), tok.get("l"), tok.get("s")) if x)
        words.update(g.lemma for g in t.glossary)
    for _, card in content.all_cards():
        if card.lemma:
            words.add(card.lemma.split()[-1])

    conn = sqlite3.connect(config.DICT_PATH)
    conn.row_factory = sqlite3.Row
    forms: list[dict] = []
    lemmas: set[str] = set(words)
    for w in sorted(words):
        for r in conn.execute("SELECT form, lemma, pos FROM forms WHERE form = ?", (w,)):
            forms.append(dict(r))
            lemmas.add(r["lemma"])
    entries = []
    for w in sorted(lemmas):
        for r in conn.execute("SELECT * FROM entries WHERE word = ?", (w,)):
            row = dict(r)
            row["es"] = json.loads(row["es"] or "[]")
            entries.append({c: row[c] for c in COLUMNS})
    out = config.CONTENT_DIR / "dictionary" / "starter.jsonl"
    with out.open("w", encoding="utf-8") as f:
        for e in entries:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
        seen = set()
        for fm in forms:
            k = (fm["form"], fm["lemma"], fm["pos"])
            if k not in seen:
                seen.add(k)
                f.write(json.dumps(fm, ensure_ascii=False) + "\n")
    print(f"✓ {len(entries)} entradas y {len(seen)} formas → {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
