"""Reader service: library list, annotated texts, word lookup, known-word stats."""

from __future__ import annotations

from deutsch_hub import cards, db, nlp
from deutsch_hub.content.loader import get_content
from deutsch_hub.content.schemas import LibraryText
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


def annotated(text: LibraryText) -> list[list[list[dict]]]:
    key = (text.id, hash(tuple(text.paragraphs)), get_dictionary().source)
    if key not in _fixed_cache:
        _fixed_cache[key] = fix_lemmas(nlp.annotate_text(text.paragraphs, cache_key=text.id))
    return _fixed_cache[key]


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
                "id": t.id,
                "title": t.title,
                "author": t.author,
                "level": t.level,
                "kind": t.kind,
                "description": t.description,
                "license": t.license,
                "cover": f"/library-files/{t.id}/{cover}" if cover else None,
                "illustrated": bool(t.illustrations),
                **cov,
            }
        )
    order = {"A1": 0, "A2": 1, "B1": 2, "B2": 3, "C1": 4}
    return sorted(out, key=lambda x: (order[x["level"]], x["title"]))


def text_payload(text_id: str) -> dict | None:
    content = get_content()
    t = content.texts.get(text_id)
    if not t:
        return None
    ann = annotated(t)
    known, studying = known_lemmas(), cards.studying_lemmas()
    return {
        "id": t.id,
        "title": t.title,
        "author": t.author,
        "level": t.level,
        "kind": t.kind,
        "year": t.year,
        "license": t.license,
        "source_url": t.source_url,
        "notes": t.notes,
        "verse": t.verse,
        "paragraphs": ann,
        "illustrations": [
            {**i.model_dump(), "url": f"/library-files/{t.id}/{i.file}"}
            for i in t.illustrations
            if (content.text_dirs[t.id] / i.file).exists()
        ],
        "questions": [q.model_dump() for q in t.questions],
        "known": sorted(known),
        "ignored": sorted(ignored_lemmas()),
        "studying": sorted(studying),
        "coverage": coverage(ann, known, studying),
        "nlp_model": nlp.model_name(),
    }


def lookup(word: str, lemma: str | None, pos: str | None, sep: str | None, text_id: str | None) -> dict:
    """Merge: curated glossary (context) > offline dictionary > spaCy info."""
    content = get_content()
    gloss = None
    if text_id and text_id in content.texts:
        wl, ll = word.lower(), (lemma or "").lower()
        for g in content.texts[text_id].glossary:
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
