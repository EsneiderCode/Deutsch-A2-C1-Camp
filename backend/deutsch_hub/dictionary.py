"""Offline German dictionary built from the German Wiktionary (kaikki.org extract).

Data license: CC BY-SA 4.0 (Wiktionary contributors, extracted by kaikki.org / wiktextract).
The full database lives in data/dictionary.db (built with `make dict`, not committed).
A small starter subset ships in content/dictionary/starter.jsonl so the reader works
before the full build.
"""

from __future__ import annotations

import json
import sqlite3
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Iterator

from deutsch_hub import config

KAIKKI_URL = "https://kaikki.org/dewiktionary/Deutsch/kaikki.org-dictionary-Deutsch.jsonl"
POS_KEEP = {"noun", "verb", "adj", "adv", "prep", "conj", "pron", "det", "particle", "intj", "num", "phrase"}
_GENDER_TAGS = {"masculine": "m", "feminine": "f", "neuter": "n"}
_ARTICLE_GENDER = {"der": "m", "die": "f", "das": "n"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS entries (
    word TEXT NOT NULL,
    pos TEXT NOT NULL,
    gender TEXT,
    plural TEXT,
    praeteritum TEXT,
    partizip2 TEXT,
    auxiliary TEXT,
    es TEXT,            -- JSON list of Spanish translations
    gloss_de TEXT,
    example TEXT,
    ipa TEXT
);
CREATE INDEX IF NOT EXISTS idx_word ON entries(word);
CREATE INDEX IF NOT EXISTS idx_word_lower ON entries(lower(word));
CREATE TABLE IF NOT EXISTS forms (
    form TEXT NOT NULL,     -- inflected form as written (Säcke, stand, gegangen)
    lemma TEXT NOT NULL,
    pos TEXT NOT NULL
);
"""
INDEXES_AFTER_LOAD = "CREATE INDEX IF NOT EXISTS idx_form ON forms(form);"


def _forms(entry: dict, *wanted: str) -> list[str]:
    out = []
    for f in entry.get("forms", []):
        tags = f.get("tags") or []
        if all(w in tags for w in wanted) and f.get("source") is None:
            out.append(f["form"])
    return out


def parse_entry(entry: dict) -> dict | None:
    """Turn one wiktextract record into a compact row (or None to skip)."""
    if entry.get("lang_code") not in (None, "de"):
        return None
    pos = entry.get("pos")
    if pos not in POS_KEEP or not entry.get("word"):
        return None
    row: dict = {"word": entry["word"], "pos": pos}

    if pos == "noun":
        gender = next((_GENDER_TAGS[t] for t in entry.get("tags", []) if t in _GENDER_TAGS), None)
        for f in entry.get("forms", []):
            tags = f.get("tags") or []
            if not gender and "nominative" in tags and "singular" in tags and f.get("article") in _ARTICLE_GENDER:
                gender = _ARTICLE_GENDER[f["article"]]
            if "nominative" in tags and "plural" in tags and "plural" not in row and f.get("form") not in ("—", "-"):
                row["plural"] = f["form"]
        row["gender"] = gender
    elif pos == "verb":
        # "stand auf" (separable) has two words; longer ones are periphrastic forms.
        past = [f for f in _forms(entry, "past") if len(f.split()) <= 2 and not f.startswith(("ich ", "er "))]
        p2 = _forms(entry, "participle-2")
        aux = [f for f in _forms(entry, "auxiliary", "perfect") if f in ("haben", "sein")]
        row["praeteritum"] = past[0] if past else None
        row["partizip2"] = p2[0] if p2 else None
        row["auxiliary"] = "/".join(dict.fromkeys(aux)) or None

    es: list[str] = []
    for t in entry.get("translations", []):
        if t.get("lang_code") == "es" and t.get("word") and t["word"] not in es:
            es.append(t["word"])
    row["es"] = json.dumps(es[:8], ensure_ascii=False)

    for sense in entry.get("senses", []):
        glosses = sense.get("glosses")
        if glosses and "gloss_de" not in row:
            row["gloss_de"] = glosses[0][:300]
        for ex in sense.get("examples", []):
            text = ex.get("text", "")
            if "example" not in row and 15 < len(text) < 160 and not ex.get("ref"):
                row["example"] = text
        if "gloss_de" in row and "example" in row:
            break
    ipa = next((s["ipa"] for s in entry.get("sounds", []) if s.get("ipa")), None)
    row["ipa"] = ipa
    if pos in ("noun", "verb", "adj"):
        row["_forms"] = sorted(
            {
                f["form"]
                for f in entry.get("forms", [])
                if f.get("form") and " " not in f["form"] and f["form"] != entry["word"]
                and f["form"] not in ("—", "-", "haben", "sein") and not f["form"].endswith("!")
            }
        )
    # Skip entries with nothing useful for a learner.
    if es == [] and "gloss_de" not in row:
        return None
    return row


COLUMNS = ["word", "pos", "gender", "plural", "praeteritum", "partizip2", "auxiliary", "es", "gloss_de", "example", "ipa"]


def build(records: Iterable[dict], db_path: Path) -> int:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = db_path.with_suffix(".tmp")
    if tmp.exists():
        tmp.unlink()
    conn = sqlite3.connect(tmp)
    conn.executescript(SCHEMA)
    n = 0
    batch: list[tuple] = []
    fbatch: list[tuple] = []
    sql = f"INSERT INTO entries VALUES ({','.join('?' * len(COLUMNS))})"
    for rec in records:
        row = parse_entry(rec)
        if not row:
            continue
        batch.append(tuple(row.get(c) for c in COLUMNS))
        fbatch += [(f, row["word"], row["pos"]) for f in row.get("_forms", [])]
        n += 1
        if len(batch) >= 5000:
            conn.executemany(sql, batch)
            conn.executemany("INSERT INTO forms VALUES (?,?,?)", fbatch)
            batch.clear()
            fbatch.clear()
    conn.executemany(sql, batch)
    conn.executemany("INSERT INTO forms VALUES (?,?,?)", fbatch)
    conn.execute(INDEXES_AFTER_LOAD)
    conn.commit()
    conn.close()
    tmp.replace(db_path)
    return n


def iter_jsonl(lines: Iterable[bytes | str]) -> Iterator[dict]:
    for line in lines:
        line = line.strip()
        if line:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


# --------------------------------------------------------------------------- lookup
class Dictionary:
    def __init__(self, db_path: Path | None = None, starter: Path | None = None):
        self.db_path = db_path or config.DICT_PATH
        self.conn: sqlite3.Connection | None = None
        if self.db_path.exists():
            self.conn = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True, check_same_thread=False)
            self.conn.row_factory = sqlite3.Row
        self.starter: dict[str, list[dict]] = {}
        self.starter_forms: dict[str, list[tuple[str, str]]] = {}
        starter = starter or config.CONTENT_DIR / "dictionary" / "starter.jsonl"
        if starter.exists():
            for line in starter.read_text("utf-8").splitlines():
                if line.strip():
                    row = json.loads(line)
                    if "form" in row:
                        self.starter_forms.setdefault(row["form"], []).append((row["lemma"], row["pos"]))
                    else:
                        self.starter.setdefault(row["word"].lower(), []).append(row)

    @property
    def source(self) -> str:
        return "full" if self.conn else "starter" if self.starter else "none"

    def lookup(self, word: str) -> list[dict]:
        rows: list[dict] = []
        if self.conn:
            cur = self.conn.execute("SELECT * FROM entries WHERE word = ?", (word,))
            rows = [dict(r) for r in cur.fetchall()]
            if not rows:
                cur = self.conn.execute("SELECT * FROM entries WHERE lower(word) = lower(?)", (word,))
                rows = [dict(r) for r in cur.fetchall()]
        else:
            rows = [dict(r) for r in self.starter.get(word.lower(), [])]
            exact = [r for r in rows if r["word"] == word]
            rows = exact or rows
        for r in rows:
            es = r.get("es")
            r["es"] = json.loads(es) if isinstance(es, str) else (es or [])
        return rows

    def has_word(self, word: str) -> bool:
        if self.conn:
            return self.conn.execute("SELECT 1 FROM entries WHERE word = ? LIMIT 1", (word,)).fetchone() is not None
        return any(r["word"] == word for r in self.starter.get(word.lower(), []))

    def lemmas_for_form(self, form: str) -> list[tuple[str, str]]:
        """(lemma, pos) pairs for an inflected form: Säcke → [(Sack, noun)]."""
        if self.conn:
            rows = self.conn.execute("SELECT lemma, pos FROM forms WHERE form = ?", (form,)).fetchall()
            return list(dict.fromkeys((r[0], r[1]) for r in rows))
        return list(dict.fromkeys(self.starter_forms.get(form, [])))


@lru_cache(maxsize=1)
def get_dictionary() -> Dictionary:
    return Dictionary()
