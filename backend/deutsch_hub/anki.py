"""Anki interoperability: export CSV / .apkg, import CSV / .apkg."""

from __future__ import annotations

import csv
import hashlib
import html
import io
import re
import sqlite3
import tempfile
import zipfile
from pathlib import Path

import genanki

from deutsch_hub.cards import DECK_TITLES, CardView

ROOT_DECK = "Deutsch Hub"


def _stable_id(name: str) -> int:
    return int(hashlib.sha1(name.encode()).hexdigest()[:8], 16) | (1 << 30)


def _to_html(text: str) -> str:
    return html.escape(text).replace("\n", "<br>")


MODEL = genanki.Model(
    _stable_id("deutsch-hub-model-v1"),
    "Deutsch Hub",
    fields=[{"name": "Front"}, {"name": "Back"}, {"name": "DH_ID"}],
    templates=[
        {
            "name": "Card 1",
            "qfmt": '<div class="front">{{Front}}</div>',
            "afmt": '{{FrontSide}}<hr id="answer"><div class="back">{{Back}}</div>',
        }
    ],
    css=".card{font-family:system-ui;font-size:22px;text-align:center;color:#eee;background:#111}"
    ".back{font-size:20px}",
    sort_field_index=0,
)


def export_csv(cards: list[CardView]) -> str:
    """Tab-separated file with Anki header lines (File → Import in Anki ≥ 2.1.55)."""
    buf = io.StringIO()
    buf.write("#separator:tab\n#html:true\n#deck column:3\n#tags column:4\n")
    w = csv.writer(buf, delimiter="\t", quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
    for c in cards:
        deck = f"{ROOT_DECK}::{DECK_TITLES.get(c.deck, c.deck)}"
        tags = f"deutsch-hub {c.deck} {c.kind}" + (f" text:{c.text_id}" if c.text_id else "")
        w.writerow([_to_html(c.front), _to_html(c.back), deck, tags])
    return buf.getvalue()


def export_apkg(cards: list[CardView], path: Path) -> Path:
    decks: dict[str, genanki.Deck] = {}
    for c in cards:
        name = f"{ROOT_DECK}::{DECK_TITLES.get(c.deck, c.deck)}"
        deck = decks.setdefault(name, genanki.Deck(_stable_id(name), name))
        note = genanki.Note(
            model=MODEL,
            fields=[_to_html(c.front), _to_html(c.back), c.id],
            guid=genanki.guid_for(c.id),
            tags=["deutsch-hub", c.deck, c.kind],
        )
        deck.add_note(note)
    genanki.Package(list(decks.values())).write_to_file(str(path))
    return path


# --------------------------------------------------------------------------- import
_TAG = re.compile(r"<[^>]+>")


def _clean(field: str) -> str:
    field = re.sub(r"<br\s*/?>|</div>|</p>", "\n", field, flags=re.I)
    field = re.sub(r"\[sound:[^\]]+\]", "", field)
    return html.unescape(_TAG.sub("", field)).strip()


def parse_csv(data: str) -> list[tuple[str, str]]:
    lines = [ln for ln in data.splitlines() if ln.strip() and not ln.startswith("#")]
    if not lines:
        return []
    sample = "\n".join(lines[:5])
    delim = "\t" if "\t" in sample else ";" if sample.count(";") > sample.count(",") else ","
    out = []
    for row in csv.reader(lines, delimiter=delim):
        if len(row) >= 2 and row[0].strip() and row[1].strip():
            out.append((_clean(row[0]), _clean(row[1])))
    return out


def parse_apkg(blob: bytes) -> list[tuple[str, str]]:
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        names = z.namelist()
        if "collection.anki21" in names:
            raw = z.read("collection.anki21")
        elif "collection.anki21b" in names:
            try:
                import zstandard
            except ImportError as e:  # pragma: no cover
                raise ValueError("Mazo en formato nuevo: instala 'zstandard' o exporta marcando 'compatibilidad con versiones antiguas'.") from e
            raw = zstandard.ZstdDecompressor().decompress(z.read("collection.anki21b"), max_output_size=1 << 30)
        elif "collection.anki2" in names:
            raw = z.read("collection.anki2")
        else:
            raise ValueError("No es un paquete .apkg válido")
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        f.write(raw)
        tmp = f.name
    try:
        conn = sqlite3.connect(tmp)
        rows = conn.execute("SELECT flds FROM notes").fetchall()
        conn.close()
    finally:
        Path(tmp).unlink(missing_ok=True)
    out = []
    for (flds,) in rows:
        parts = flds.split("\x1f")
        if len(parts) >= 2:
            front, back = _clean(parts[0]), _clean(parts[1])
            if front and back:
                out.append((front, back))
    return out
