"""Load /content into typed objects. Pure functions + a cached `get_content()`."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml

from deutsch_hub import config
from deutsch_hub.content.schemas import (
    Card,
    Deck,
    Diagnostic,
    Lesson,
    LibraryText,
    Module,
    Roadmap,
    Sources,
    WritingSet,
    WritingTask,
)


class ContentError(Exception):
    pass


def read_yaml(path: Path) -> dict:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:  # pragma: no cover - message passthrough
        raise ContentError(f"{path}: YAML inválido: {e}") from e
    if not isinstance(data, dict):
        raise ContentError(f"{path}: se esperaba un mapa YAML")
    return data


@dataclass
class LoadedLesson:
    lesson: Lesson
    module_id: str
    folder: Path
    grammar_md: str
    cheatsheet_md: str


@dataclass
class Content:
    root: Path
    roadmap: Roadmap
    modules: dict[str, Module] = field(default_factory=dict)
    lessons: dict[str, LoadedLesson] = field(default_factory=dict)
    diagnostics: dict[str, Diagnostic] = field(default_factory=dict)
    texts: dict[str, LibraryText] = field(default_factory=dict)
    text_dirs: dict[str, Path] = field(default_factory=dict)
    decks: dict[str, Deck] = field(default_factory=dict)
    sources: Sources | None = None
    writing: dict[str, WritingTask] = field(default_factory=dict)

    def all_cards(self) -> list[tuple[str, Card]]:
        """(origin, card) for every card in lessons and decks."""
        out: list[tuple[str, Card]] = []
        for lid, ll in self.lessons.items():
            out += [(f"lesson:{lid}", c) for c in ll.lesson.cards]
        for did, d in self.decks.items():
            out += [(f"deck:{did}", c) for c in d.cards]
        return out

    def card_index(self) -> dict[str, Card]:
        return {c.id: c for _, c in self.all_cards()}

    def lessons_for_skill(self, skill: str) -> list[str]:
        return [lid for lid, ll in self.lessons.items() if skill in ll.lesson.skills]


def load_content(root: Path | None = None) -> Content:
    root = root or config.CONTENT_DIR
    content = Content(root=root, roadmap=Roadmap.model_validate(read_yaml(root / "roadmap.yaml")))

    for mfile in sorted((root / "modules").glob("*/module.yaml")):
        module = Module.model_validate(read_yaml(mfile))
        content.modules[module.id] = module
        for lid in module.lessons:
            folder = mfile.parent / "lessons" / lid
            lfile = folder / "lesson.yaml"
            if not lfile.exists():
                raise ContentError(f"{mfile}: falta la lección {lid} ({lfile})")
            lesson = Lesson.model_validate(read_yaml(lfile))
            if lesson.id != lid:
                raise ContentError(f"{lfile}: id '{lesson.id}' ≠ carpeta '{lid}'")
            g, c = folder / lesson.grammar, folder / lesson.cheatsheet
            for p in (g, c):
                if not p.exists():
                    raise ContentError(f"{lfile}: falta {p.name}")
            content.lessons[lid] = LoadedLesson(lesson, module.id, folder, g.read_text("utf-8"), c.read_text("utf-8"))

    for dfile in sorted((root / "diagnostic").glob("*.yaml")):
        d = Diagnostic.model_validate(read_yaml(dfile))
        content.diagnostics[d.id] = d

    for tfile in sorted((root / "library").glob("*/text.yaml")):
        t = LibraryText.model_validate(read_yaml(tfile))
        content.texts[t.id] = t
        content.text_dirs[t.id] = tfile.parent

    for kfile in sorted((root / "decks").glob("*.yaml")):
        d = Deck.model_validate(read_yaml(kfile))
        content.decks[d.id] = d

    for wfile in sorted((root / "writing").glob("*.yaml")):
        for task in WritingSet.model_validate(read_yaml(wfile)).tasks:
            if task.id in content.writing:
                raise ContentError(f"{wfile}: tarea de escritura duplicada '{task.id}'")
            content.writing[task.id] = task

    sfile = root / "sources.yaml"
    if sfile.exists():
        content.sources = Sources.model_validate(read_yaml(sfile))
    return content


@lru_cache(maxsize=1)
def get_content() -> Content:
    return load_content()
