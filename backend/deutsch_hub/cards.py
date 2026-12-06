"""Unified view over content cards (YAML) and user cards (SQLite, e.g. from the reader)."""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import asdict, dataclass

from deutsch_hub import db
from deutsch_hub.content.loader import get_content
from deutsch_hub.content.schemas import Card

ARTICLE = {"m": "der", "f": "die", "n": "das", "pl": "die"}
DECK_TITLES = {
    "vocab": "Vocabulario",
    "verbs": "Verbos",
    "grammar": "Gramática",
    "redemittel": "Redemittel",
    "false_friends": "Falsos amigos",
    "errors": "Mis errores",
}


@dataclass
class CardView:
    id: str
    deck: str
    kind: str
    front: str
    back: str
    gender: str | None
    lemma: str | None
    origin: str  # lesson:<id> | deck:<id> | user
    context_de: str | None = None
    text_id: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def noun_label(lemma: str, gender: str | None, plural: str | None) -> str:
    art = ARTICLE.get(gender or "", "")
    base = f"{art} {lemma}".strip()
    if plural and plural not in ("—", "-"):
        return f"{base}, die {plural}"
    if plural in ("—", "-"):
        return f"{base} (sin plural)"
    return base


def verb_label(card: Card) -> str:
    v = card.verb
    if not v:
        return card.lemma or ""
    aux = "ist" if v.auxiliary == "sein" else "hat" if v.auxiliary == "haben" else "hat/ist"
    s = f"{card.lemma} – {v.praeteritum} – {aux} {v.partizip2}"
    if v.preposition:
        s += f"  ·  {v.preposition}"
    if v.separable:
        s += "  (separable)"
    return s


def _example(card: Card) -> str:
    return f"\n\n{card.example.de}\n— {card.example.es}" if card.example else ""


def render(card: Card, origin: str, context_de: str | None = None, text_id: str | None = None) -> CardView:
    k = card.kind
    if k == "noun":
        front = card.es or ""
        back = noun_label(card.lemma or "", card.gender, card.plural) + _example(card)
    elif k == "verb":
        front = card.es or ""
        back = verb_label(card) + _example(card)
    elif k in ("adjective", "word"):
        front = card.es or ""
        back = (card.lemma or "") + _example(card)
    elif k == "false_friend":
        front = f"{card.lemma}\n(¡falso amigo!)"
        back = f"= {card.es}" + (f"\n{card.note}" if card.note else "") + _example(card)
    else:
        front, back = card.front or "", (card.back or "") + _example(card)
    if context_de:
        # Reader cards: recognition direction, with the sentence from the book.
        word = card.lemma or ""
        front = f"{_lemma_head(card)}\n\n«{context_de}»"
        meaning = card.es or card.back or ""
        details = noun_label(word, card.gender, card.plural) if k == "noun" else verb_label(card) if k == "verb" else ""
        back = "\n".join(x for x in (meaning, details) if x)
    if card.note and k != "false_friend" and not context_de:
        back += f"\n\nNota: {card.note}"
    return CardView(card.id, card.deck, k, front, back, card.gender, card.lemma, origin, context_de, text_id)


def _lemma_head(card: Card) -> str:
    if card.kind == "noun":
        return f"{ARTICLE.get(card.gender or '', '')} {card.lemma}".strip()
    return card.lemma or card.front or ""


# --------------------------------------------------------------------------- user cards
def create_user_card(card_fields: dict, context_de: str | None = None, text_id: str | None = None) -> CardView:
    base = re.sub(r"[^a-z0-9]+", "-", (card_fields.get("lemma") or "card").lower()).strip("-")[:40] or "card"
    card_fields = {**card_fields, "id": f"u-{base}-{uuid.uuid4().hex[:6]}"}
    card = Card.model_validate(card_fields)
    with db.tx() as c:
        c.execute(
            "INSERT INTO user_cards(id, deck, kind, data, context_de, text_id, created_at) VALUES (?,?,?,?,?,?,?)",
            (card.id, card.deck, card.kind, card.model_dump_json(exclude_none=True), context_de, text_id, db.now()),
        )
    return render(card, "user", context_de, text_id)


def user_cards() -> list[CardView]:
    rows = db.get_conn().execute("SELECT * FROM user_cards ORDER BY created_at").fetchall()
    return [render(Card.model_validate(json.loads(r["data"])), "user", r["context_de"], r["text_id"]) for r in rows]


def delete_user_card(card_id: str) -> None:
    with db.tx() as c:
        c.execute("DELETE FROM user_cards WHERE id=?", (card_id,))
        c.execute("DELETE FROM srs WHERE card_id=?", (card_id,))


def all_cards() -> dict[str, CardView]:
    out = {card.id: render(card, origin) for origin, card in get_content().all_cards()}
    out.update({c.id: c for c in user_cards()})
    return out


def studying_lemmas() -> set[str]:
    """Lemmas currently in the SRS queue (for highlighting in the reader)."""
    ids = {r["card_id"] for r in db.get_conn().execute("SELECT card_id FROM srs").fetchall()}
    return {c.lemma for cid, c in all_cards().items() if cid in ids and c.lemma}
