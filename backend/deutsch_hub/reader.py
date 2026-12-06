"""Reader service: library list, annotated texts, word lookup, known-word stats."""

from __future__ import annotations

from deutsch_hub import cards, db, nlp, userlib
from deutsch_hub.content.loader import get_content
from deutsch_hub.content.schemas import GlossEntry, LibraryText
from deutsch_hub.dictionary import get_dictionary

# Very frequent function words count as "known" from day one so the % is meaningful.
BASIC_LEMMAS = set(
    """der die das ein eine einer kein und oder aber denn sondern ich du er sie es wir ihr
    mein dein sein unser euer sich nicht auch noch schon so wie als wenn dass da dann
    in an auf aus bei mit nach von zu für über unter vor hinter neben zwischen durch um
    ohne gegen bis sein haben werden können müssen wollen sollen dürfen mögen ja nein
    hier dort was wer wo wann warum wie man alle viel mehr sehr nur jetzt immer""".split()
)


def known_lemmas() -> set[str]:
    rows = db.get_conn().execute("SELECT lemma FROM known_words WHERE status='known'").fetchall()
    return {r["lemma"] for r in rows} | BASIC_LEMMAS


def ignored_lemmas() -> set[str]:
    rows = db.get_conn().execute("SELECT lemma FROM known_words WHERE status='ignored'").fetchall()
    return {r["lemma"] for r in rows}


def set_word_status(lemma: str, status: str | None) -> None:
    with db.tx() as c:
        if status is None:
            c.execute("DELETE FROM known_words WHERE lemma=?", (lemma,))
        else:
            c.execute(
                "INSERT INTO known_words(lemma, status, ts) VALUES (?,?,?) "
                "ON CONFLICT(lemma) DO UPDATE SET status=excluded.status, ts=excluded.ts",
                (lemma, status, db.now()),
            )


def _key(lemma: str) -> str:
    return lemma.lower()


def coverage(annotated: list[list[list[dict]]], known: set[str], studying: set[str]) -> dict:
    known_k = {_key(x) for x in known}
    study_k = {_key(x) for x in studying}
    total = k = s = 0
    unique: set[str] = set()
    for para in annotated:
        for sent in para:
            for t in sent:
                if not t.get("w") or t.get("p") == "PROPN":
                    continue
                lemma = _key(t.get("s") or t.get("l") or t["t"])
                total += 1
                unique.add(lemma)
                if lemma in known_k:
                    k += 1
                elif lemma in study_k:
                    s += 1
    pct = round(100 * k / total) if total else 0
    return {"words": total, "unique": len(unique), "known_pct": pct, "studying_pct": round(100 * s / total) if total else 0}


_POS_MAP = {"NOUN": "noun", "VERB": "verb", "AUX": "verb", "ADJ": "adj"}
_fixed_cache: dict[tuple, list] = {}


def fix_lemmas(ann: list[list[list[dict]]], dictionary=None) -> list[list[list[dict]]]:
    """spaCy's small model guesses some lemmas wrong (Säcke → *Säck). If the guessed
    lemma is not a dictionary headword, look the surface form up in the form index."""
    d = dictionary or get_dictionary()
    if d.source == "none":
        return ann
    memo: dict[tuple[str, str, str], str | None] = {}
    for para in ann:
        for sent in para:
            for t in sent:
                pos = _POS_MAP.get(t.get("p", ""))
                if not pos or t.get("s"):
                    continue
                key = (t["t"], t["l"], pos)
                if key not in memo:
                    memo[key] = None
                    if not d.has_word(t["l"]):
                        for form in (t["t"], t["t"].lower()):
                            cands = [lem for lem, p in d.lemmas_for_form(form) if p == pos]
                            if cands:
                                memo[key] = cands[0]
                                break
                if memo[key]:
                    t["l"] = memo[key]
    return ann


def _annotate(cache_key: str, paragraphs: list[str]) -> list[list[list[dict]]]:
    key = (cache_key, hash(tuple(paragraphs)), get_dictionary().source)
    if key not in _fixed_cache:
        _fixed_cache[key] = fix_lemmas(nlp.annotate_text(paragraphs, cache_key=cache_key))
    return _fixed_cache[key]


def annotated(text: LibraryText) -> list[list[list[dict]]]:
    return _annotate(text.id, list(text.paragraphs))


# --------------------------------------------------------------------------- unified documents
def get_doc(doc_id: str) -> dict | None:
    """Content text or user book, as {meta…, parts:[{title, paragraphs}], glossary, questions}."""
    content = get_content()
    t = content.texts.get(doc_id)
    if t:
        folder = content.text_dirs[t.id]
        return {
            "id": t.id, "title": t.title, "author": t.author, "level": t.level, "kind": t.kind, "year": t.year,
            "license": t.license, "source_url": t.source_url, "notes": t.notes, "verse": t.verse,
            "description": t.description, "origin": "content",
            "parts": [{"title": t.title, "paragraphs": list(t.paragraphs)}],
            "illustrations": [
                {**i.model_dump(), "url": f"/library-files/{t.id}/{i.file}"}
                for i in t.illustrations if (folder / i.file).exists()
            ],
            "glossary": [g.model_dump() for g in t.glossary],
            "questions": [q.model_dump() for q in t.questions],
        }
    b = userlib.get_book(doc_id)
    if b:
        return {
            "id": b["id"], "title": b["title"], "author": b.get("author", "—"), "level": b.get("level", "B1"),
            "kind": b.get("kind", "imported"), "year": None, "license": b.get("license", ""),
            "source_url": b.get("source_url"), "notes": b.get("notes"), "verse": False,
            "description": b.get("description", ""), "origin": "user", "parts": b["parts"], "illustrations": [],
            "glossary": b.get("glossary", []), "questions": b.get("questions", []),
        }
    return None


def _part_key(doc_id: str, part: int) -> str:
    return doc_id if part == 0 else f"{doc_id}--{part}"


def library() -> list[dict]:
    content = get_content()
    known, studying = known_lemmas(), cards.studying_lemmas()
    out = []
    for t in content.texts.values():
        cov = coverage(annotated(t), known, studying)
        folder = content.text_dirs[t.id]
        cover = next((i.file for i in t.illustrations if (folder / i.file).exists()), None)
        out.append(
            {
                "id": t.id, "title": t.title, "author": t.author, "level": t.level, "kind": t.kind,
                "description": t.description, "license": t.license,
                "cover": f"/library-files/{t.id}/{cover}" if cover else None,
                "illustrated": bool(t.illustrations), "origin": "content", "parts": 1, **cov,
            }
        )
    for b in userlib.list_books():
        first = b["parts"][0]["paragraphs"] if b["parts"] else []
        cov = coverage(_annotate(_part_key(b["id"], 0), first), known, studying) if first else coverage([], known, studying)
        out.append(
            {
                "id": b["id"], "title": b["title"], "author": b.get("author", "—"), "level": b.get("level", "B1"),
                "kind": b.get("kind", "imported"), "description": b.get("description", ""), "license": b.get("license", ""),
                "cover": None, "illustrated": False, "origin": "user", "parts": len(b["parts"]), **cov,
            }
        )
    order = {"A1": 0, "A2": 1, "B1": 2, "B2": 3, "C1": 4}
    return sorted(out, key=lambda x: (order.get(x["level"], 9), x["origin"] != "content", x["title"]))


def reading_position(doc_id: str) -> dict:
    row = db.get_conn().execute("SELECT part, paragraph, finished FROM reading_progress WHERE text_id=?", (doc_id,)).fetchone()
    return dict(row) if row else {"part": 0, "paragraph": 0, "finished": 0}


def set_reading_position(doc_id: str, part: int, paragraph: int, finished: bool = False) -> None:
    with db.tx() as c:
        c.execute(
            "INSERT INTO reading_progress(text_id, part, paragraph, finished, ts) VALUES (?,?,?,?,?) "
            "ON CONFLICT(text_id) DO UPDATE SET part=excluded.part, paragraph=excluded.paragraph, "
            "finished=max(finished, excluded.finished), ts=excluded.ts",
            (doc_id, part, paragraph, int(finished), db.now()),
        )


def text_payload(text_id: str, part: int = 0) -> dict | None:
    doc = get_doc(text_id)
    if not doc:
        return None
    part = max(0, min(part, len(doc["parts"]) - 1))
    paras = doc["parts"][part]["paragraphs"]
    ann = _annotate(_part_key(text_id, part), paras)
    known, studying = known_lemmas(), cards.studying_lemmas()
    last = part == len(doc["parts"]) - 1
    return {
        **{k: v for k, v in doc.items() if k not in ("parts", "glossary", "questions")},
        "part": part,
        "parts": [p["title"] for p in doc["parts"]],
        "paragraphs": ann,
        "illustrations": doc["illustrations"] if part == 0 else [],
        "questions": doc["questions"] if last else [],
        "known": sorted(known),
        "ignored": sorted(ignored_lemmas()),
        "studying": sorted(studying),
        "coverage": coverage(ann, known, studying),
        "position": reading_position(text_id),
        "nlp_model": nlp.model_name(),
    }


def lookup(word: str, lemma: str | None, pos: str | None, sep: str | None, text_id: str | None) -> dict:
    """Merge: curated glossary (context) > offline dictionary > spaCy info."""
    gloss = None
    doc = get_doc(text_id) if text_id else None
    if doc:
        wl, ll = word.lower(), (lemma or "").lower()
        for gd in doc["glossary"]:
            g = GlossEntry.model_validate(gd)
            s = g.surface.lower()
            if s == wl or g.lemma.lower() in (ll, (sep or "").lower()) or s == (sep or "").lower():
                gloss = g
                break
    head = sep or (gloss.lemma if gloss else None) or lemma or word
    d = get_dictionary()
    candidates = d.lookup(head)
    if not candidates and lemma and lemma != head:
        candidates = d.lookup(lemma)
    if not candidates:
        for lem, _pos in d.lemmas_for_form(word) or d.lemmas_for_form(word.lower()):
            candidates = d.lookup(lem)
            if candidates:
                head = lem
                break
    if not candidates and word != head:
        candidates = d.lookup(word)
    want = {"NOUN": "noun", "PROPN": "noun", "VERB": "verb", "AUX": "verb", "ADJ": "adj", "ADV": "adv", "ADP": "prep"}.get(pos or "")
    candidates.sort(key=lambda r: (r["pos"] != want, not r.get("es")))
    entry = candidates[0] if candidates else None

    result: dict = {
        "word": word,
        "lemma": head,
        "pos": (entry or {}).get("pos") or want,
        "gender": (gloss.gender if gloss and gloss.gender else None) or (entry or {}).get("gender"),
        "plural": (gloss.plural if gloss and gloss.plural else None) or (entry or {}).get("plural"),
        "praeteritum": (entry or {}).get("praeteritum"),
        "partizip2": (entry or {}).get("partizip2"),
        "auxiliary": (entry or {}).get("auxiliary"),
        "separable": bool(sep),
        "es_context": gloss.es if gloss else None,
        "es": (entry or {}).get("es", []),
        "gloss_de": (entry or {}).get("gloss_de"),
        "example": (entry or {}).get("example"),
        "ipa": (entry or {}).get("ipa"),
        "note": gloss.note if gloss else None,
        "dictionary": d.source,
        "found": bool(entry or gloss),
    }
    return result
