"""Answer checking with useful feedback (Spanish UI text)."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

_QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "„": '"'})


def normalize(s: str) -> str:
    s = unicodedata.normalize("NFC", s).translate(_QUOTES)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _loose(s: str) -> str:
    """Comparison key that ignores final punctuation and spaces around commas."""
    s = normalize(s).rstrip(".!?").strip()
    return re.sub(r"\s*,\s*", ", ", s)


def _fold(s: str) -> str:
    """Even looser: no case, ß→ss, umlauts → base vowel. Used only to say 'casi'."""
    s = _loose(s).lower().replace("ß", "ss")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


@dataclass
class Result:
    correct: bool
    expected: list[str]
    feedback: str
    details: list[dict] = field(default_factory=list)


def _near_miss(given: str, expected: str) -> str | None:
    if _fold(given) == _fold(expected):
        if given.lower() == expected.lower():
            return "Casi: revisa las mayúsculas (en alemán todos los sustantivos van con mayúscula)."
        return "Casi: revisa las diéresis (ä, ö, ü) o la ß."
    return None


def check_text(given: str, accepted: list[str]) -> tuple[bool, str | None]:
    g = _loose(given)
    for a in accepted:
        if g == _loose(a):
            return True, None
    for a in accepted:
        hint = _near_miss(given, a)
        if hint:
            return False, hint
    return False, None


def check_gap(answers_given: list[str], answers: list[list[str]]) -> Result:
    details = []
    all_ok = True
    for i, accepted in enumerate(answers):
        given = answers_given[i] if i < len(answers_given) else ""
        ok, hint = check_text(given, accepted)
        all_ok &= ok
        details.append({"gap": i, "given": given, "correct": ok, "expected": accepted[0], "hint": hint})
    wrong = [d for d in details if not d["correct"]]
    if all_ok:
        fb = "¡Correcto!"
    else:
        fb = "; ".join(
            f"hueco {d['gap'] + 1}: escribiste «{d['given'] or '—'}», era «{d['expected']}»"
            + (f" ({d['hint']})" if d["hint"] else "")
            for d in wrong
        )
    return Result(all_ok, [a[0] for a in answers], fb, details)


def check_choice(given: int, answer: int, options: list[str], option_feedback: dict[int, str]) -> Result:
    ok = given == answer
    if ok:
        fb = "¡Correcto!"
    else:
        picked = options[given] if 0 <= given < len(options) else "—"
        fb = option_feedback.get(given) or f"Elegiste «{picked}». La respuesta es «{options[answer]}»."
    return Result(ok, [options[answer]], fb)


def check_sentence(given: str, solutions: list[str]) -> Result:
    ok, hint = check_text(given, solutions)
    if ok:
        return Result(True, solutions, "¡Correcto!")
    fb = f"Una solución correcta: «{solutions[0]}»."
    if hint:
        fb = f"{hint} {fb}"
    return Result(False, solutions, fb)
