"""User library: your own books (TXT / EPUB / PDF) and AI-generated texts.

Stored as JSON in data/user_library/ (outside git, never redistributed).
A book is split into parts of ~1200 words so the reader stays fast.
"""

from __future__ import annotations

import html
import io
import json
import re
import uuid
import zipfile
from pathlib import Path
from posixpath import dirname, join, normpath

from deutsch_hub import config, db

PART_WORDS = 1200


def _dir() -> Path:
    d = config.USER_LIBRARY_DIR
    d.mkdir(parents=True, exist_ok=True)
    return d


def _slug(s: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", s.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")).strip("-")
    return (s or "texto")[:40]


def _words(p: str) -> int:
    return len(p.split())


def split_parts(sections: list[tuple[str, list[str]]], limit: int = PART_WORDS) -> list[dict]:
    """Merge tiny sections and split big ones so every part has ≲ limit words."""
    parts: list[dict] = []
    cur: dict | None = None
    for title, paras in sections:
        paras = [p for p in paras if p.strip()]
        if not paras:
            continue
        if cur and sum(map(_words, cur["paragraphs"])) + sum(map(_words, paras)) <= limit // 2:
            cur["paragraphs"] += paras
            continue
        cur = {"title": title, "paragraphs": []}
        parts.append(cur)
        n = 0
        for p in paras:
            if n and n + _words(p) > limit:
                cur = {"title": f"{title} (cont.)", "paragraphs": []}
                parts.append(cur)
                n = 0
            cur["paragraphs"].append(p)
            n += _words(p)
    for i, p in enumerate(parts):
        if not p["title"]:
            p["title"] = f"Parte {i + 1}"
    return parts


# --------------------------------------------------------------------------- parsers
def paragraphs_from_text(text: str) -> list[str]:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    blocks = re.split(r"\n\s*\n", text)
    out = []
    for b in blocks:
        lines = [ln.strip() for ln in b.split("\n") if ln.strip()]
        if not lines:
            continue
        # Join hard-wrapped lines; repair words hyphenated at line end (Wort-\nende).
        p = ""
        for ln in lines:
            if p.endswith("-") and ln[:1].islower():
                p = p[:-1] + ln
            else:
                p = f"{p} {ln}".strip()
        out.append(p)
    return out


def parse_txt(blob: bytes) -> list[tuple[str, list[str]]]:
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = blob.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    paras = paragraphs_from_text(text)
    sections: list[tuple[str, list[str]]] = []
    title, buf = "", []
    for p in paras:
        if re.match(r"^(Kapitel|KAPITEL|Chapter|Teil)\b.{0,60}$", p):
            if buf:
                sections.append((title, buf))
            title, buf = p, []
        else:
            buf.append(p)
    sections.append((title, buf))
    return sections


_BLOCK = re.compile(r"<(p|h[1-6]|li|blockquote|div)\b[^>]*>(.*?)</\1>", re.S | re.I)


def _html_paragraphs(xhtml: str) -> tuple[str, list[str]]:
    xhtml = re.sub(r"<(script|style|head)\b.*?</\1>", "", xhtml, flags=re.S | re.I)
    title = ""
    paras = []
    for m in _BLOCK.finditer(xhtml):
        inner = m.group(2)
        if re.search(r"<(p|div)\b", inner, re.I):
            continue  # container; its children are matched separately
        txt = html.unescape(re.sub(r"<br\s*/?>", "\n", inner, flags=re.I))
        txt = re.sub(r"<[^>]+>", "", txt)
        txt = re.sub(r"[ \t]+", " ", txt).strip()
        if not txt:
            continue
        if m.group(1).lower().startswith("h") and not title:
            title = txt
        else:
            paras.append(txt)
    return title, paras


def parse_epub(blob: bytes) -> tuple[str | None, list[tuple[str, list[str]]]]:
    z = zipfile.ZipFile(io.BytesIO(blob))
    container = z.read("META-INF/container.xml").decode("utf-8", "ignore")
    opf_path = re.search(r'full-path="([^"]+)"', container).group(1)  # type: ignore[union-attr]
    opf = z.read(opf_path).decode("utf-8", "ignore")
    book_title = re.search(r"<dc:title[^>]*>(.*?)</dc:title>", opf, re.S)
    manifest = {m.group(1): m.group(2) for m in re.finditer(r'<item\b[^>]*?id="([^"]+)"[^>]*?href="([^"]+)"', opf)}
    manifest.update({m.group(2): m.group(1) for m in re.finditer(r'<item\b[^>]*?href="([^"]+)"[^>]*?id="([^"]+)"', opf)})
    spine = re.findall(r'<itemref\b[^>]*idref="([^"]+)"', opf)
    base = dirname(opf_path)
    sections = []
    for idref in spine:
        href = manifest.get(idref)
        if not href:
            continue
        path = normpath(join(base, href.split("#")[0])) if base else href.split("#")[0]
        try:
            title, paras = _html_paragraphs(z.read(path).decode("utf-8", "ignore"))
        except KeyError:
            continue
        sections.append((title, paras))
    return (html.unescape(book_title.group(1)).strip() if book_title else None), sections


def parse_pdf(blob: bytes) -> list[tuple[str, list[str]]]:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(blob))
    text = "\n\n".join((page.extract_text() or "") for page in reader.pages)
    # PDFs rarely keep blank lines between paragraphs: treat a line ending in .!?“ as paragraph end.
    text = re.sub(r"([.!?“\"])\n(?=[A-ZÄÖÜ„])", r"\1\n\n", text)
    return [("", paragraphs_from_text(text))]


# --------------------------------------------------------------------------- storage
def save_book(title: str, author: str, level: str, kind: str, parts: list[dict], **extra) -> dict:
    if not parts:
        raise ValueError("No encontré texto en el archivo.")
    book = {
        "id": f"u-{_slug(title)}-{uuid.uuid4().hex[:5]}",
        "title": title,
        "author": author,
        "level": level,
        "kind": kind,
        "license": extra.pop("license", "Uso personal (no se redistribuye)"),
        "source_url": extra.pop("source_url", None),
        "description": extra.pop("description", ""),
        "parts": parts,
        "glossary": extra.pop("glossary", []),
        "questions": extra.pop("questions", []),
        "created_at": db.now(),
        **extra,
    }
    (_dir() / f"{book['id']}.json").write_text(json.dumps(book, ensure_ascii=False), "utf-8")
    return book


def import_file(filename: str, blob: bytes, title: str | None, author: str | None, level: str) -> dict:
    name = filename.lower()
    if name.endswith(".epub"):
        epub_title, sections = parse_epub(blob)
        title = title or epub_title
    elif name.endswith(".pdf"):
        sections = parse_pdf(blob)
    elif name.endswith((".txt", ".md")):
        sections = parse_txt(blob)
    else:
        raise ValueError("Formato no soportado: usa .txt, .epub o .pdf")
    title = title or Path(filename).stem.replace("_", " ")
    return save_book(title, author or "—", level, "imported", split_parts(sections))


def list_books() -> list[dict]:
    out = []
    for f in sorted(_dir().glob("u-*.json")):
        try:
            out.append(json.loads(f.read_text("utf-8")))
        except (OSError, json.JSONDecodeError):
            continue
    return out


def get_book(book_id: str) -> dict | None:
    if not re.fullmatch(r"u-[a-z0-9-]+", book_id):
        return None
    f = _dir() / f"{book_id}.json"
    return json.loads(f.read_text("utf-8")) if f.exists() else None


def delete_book(book_id: str) -> bool:
    if not re.fullmatch(r"u-[a-z0-9-]+", book_id):
        return False
    f = _dir() / f"{book_id}.json"
    if f.exists():
        f.unlink()
        return True
    return False
