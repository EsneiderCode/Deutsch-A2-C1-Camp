"""Local German NLP for the reader: tokens, lemmas, POS, gender, separable verbs.

Uses spaCy `de_core_news_sm` when installed; falls back to a regex tokenizer so the
app still works (without lemmas) if the model is missing.
"""

from __future__ import annotations

import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path

from deutsch_hub import config

ANNOTATION_VERSION = "1"
_GENDER = {"Masc": "m", "Fem": "f", "Neut": "n"}


@lru_cache(maxsize=1)
def _nlp():
    try:
        import spacy

        return spacy.load("de_core_news_sm", disable=["ner"])
    except Exception:  # pragma: no cover - depends on the environment
        return None


def model_name() -> str:
    nlp = _nlp()
    return f"spacy:{nlp.meta['name']}-{nlp.meta['version']}" if nlp else "regex-fallback"


def _token_dict(tok, sep_lemma: str | None) -> dict:
    is_word = tok.is_alpha or bool(re.match(r"^[\wäöüÄÖÜß'-]+$", tok.text)) and not tok.is_punct
    d: dict = {"t": tok.text, "ws": tok.whitespace_}
    if not is_word or tok.pos_ in ("PUNCT", "SPACE", "NUM", "X"):
        return d
    lemma = tok.lemma_
    if tok.pos_ in ("NOUN", "PROPN") and lemma:
        lemma = lemma[0].upper() + lemma[1:]
    elif lemma and tok.pos_ not in ("NOUN", "PROPN"):
        lemma = lemma.lower()
    d.update({"w": 1, "l": lemma, "p": tok.pos_})
    if tok.pos_ == "NOUN":
        g = tok.morph.get("Gender")
        num = tok.morph.get("Number")
        if g:
            d["g"] = _GENDER.get(g[0])
        if num == ["Plur"]:
            d["pl"] = 1
        case = tok.morph.get("Case")
        if case:
            d["c"] = case[0]
    if sep_lemma:
        d["s"] = sep_lemma
    return d


def annotate_paragraph(text: str) -> list[list[dict]]:
    """Return sentences → tokens for one paragraph."""
    nlp = _nlp()
    if nlp is None:
        return [_fallback(text)]
    doc = nlp(text)
    sep: dict[int, str] = {}
    for tok in doc:
        if tok.dep_ == "svp" and tok.tag_ == "PTKVZ" and tok.head.pos_ in ("VERB", "AUX"):
            full = (tok.text.lower() + tok.head.lemma_.lower()).replace(" ", "")
            sep[tok.i] = full
            sep[tok.head.i] = full
    sentences: list[list[dict]] = []
    for sent in doc.sents:
        sentences.append([_token_dict(t, sep.get(t.i)) for t in sent])
    return sentences


_WORD = re.compile(r"([A-Za-zÄÖÜäöüß]+(?:-[A-Za-zÄÖÜäöüß]+)*)|(\s+)|(.)")


def _fallback(text: str) -> list[dict]:
    out: list[dict] = []
    for m in _WORD.finditer(text):
        word, space, other = m.groups()
        if space and out:
            out[-1]["ws"] += space
        elif word:
            out.append({"t": word, "ws": "", "w": 1, "l": word, "p": "X"})
        elif other:
            out.append({"t": other, "ws": ""})
    return out


def annotate_text(paragraphs: list[str], cache_key: str, cache_dir: Path | None = None) -> list[list[list[dict]]]:
    cache_dir = cache_dir or config.CACHE_DIR / "annotations"
    digest = hashlib.sha1(
        json.dumps([ANNOTATION_VERSION, model_name(), paragraphs]).encode("utf-8")
    ).hexdigest()[:12]
    path = cache_dir / f"{cache_key}-{digest}.json"
    if path.exists():
        return json.loads(path.read_text("utf-8"))
    result = [annotate_paragraph(p) for p in paragraphs]
    cache_dir.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, ensure_ascii=False), "utf-8")
    return result


def sentence_text(tokens: list[dict]) -> str:
    return "".join(t["t"] + t["ws"] for t in tokens).strip()
