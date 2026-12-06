"""Strict Pydantic schemas for everything under /content.

Every model forbids unknown keys so typos in YAML fail loudly in `validate-content`.
"""

from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Level = Literal["A1", "A2", "B1", "B2", "C1"]
Gender = Literal["m", "f", "n", "pl"]  # "pl" = plural-only noun (die Leute)
Skill = Literal[
    "articles",
    "cases_nom_acc",
    "cases_dat",
    "prepositions",
    "separable_verbs",
    "perfekt",
    "word_order",
    "modal_verbs",
    "adjective_endings",
    "subordinate_clauses",
    "relative_clauses",
    "praeteritum",
    "konjunktiv2",
    "passive",
    "connectors",
    "nominalization",
    "verbs_prepositions",
    "konjunktiv1",
    "participle_attributes",
    "funktionsverbgefuege",
    "modal_subjective",
]
DeckName = Literal["vocab", "verbs", "grammar", "redemittel", "false_friends", "errors"]
Id = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]*$", min_length=2, max_length=80)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# --------------------------------------------------------------------------- examples
class Example(Strict):
    de: str
    es: str


# --------------------------------------------------------------------------- cards
class VerbForms(Strict):
    praeteritum: str
    partizip2: str
    auxiliary: Literal["haben", "sein", "haben/sein"]
    separable: bool = False
    preposition: str | None = None  # e.g. "auf + Akk"


class Card(Strict):
    """One flashcard. `kind` decides which fields are mandatory."""

    id: Id
    deck: DeckName
    kind: Literal["noun", "verb", "adjective", "word", "phrase", "rule", "false_friend", "error"]
    front: str | None = None  # for rules/phrases/errors: the question side
    back: str | None = None
    lemma: str | None = None
    gender: Gender | None = None
    plural: str | None = None  # "—" when there is no plural
    es: str | None = None
    verb: VerbForms | None = None
    example: Example | None = None
    note: str | None = None

    @model_validator(mode="after")
    def _check_kind(self) -> "Card":
        if self.kind == "noun":
            if not (self.lemma and self.gender and self.plural and self.es):
                raise ValueError(f"card {self.id}: a noun needs lemma, gender, plural and es")
        elif self.kind == "verb":
            if not (self.lemma and self.verb and self.es):
                raise ValueError(f"card {self.id}: a verb needs lemma, verb forms and es")
        elif self.kind in ("adjective", "word", "false_friend"):
            if not (self.lemma and self.es):
                raise ValueError(f"card {self.id}: needs lemma and es")
        else:  # phrase, rule, error
            if not (self.front and self.back):
                raise ValueError(f"card {self.id}: needs front and back")
        return self


# --------------------------------------------------------------------------- exercises
class _ExerciseBase(Strict):
    id: Id
    prompt: str = Field(min_length=3)
    explanation: str = Field(min_length=10)
    hint: str | None = None


class GapExercise(_ExerciseBase):
    """Lückentext. `text` contains one or more `___`; one answer list per gap."""

    type: Literal["gap"]
    text: str
    answers: list[list[str]]

    @model_validator(mode="after")
    def _gaps_match(self) -> "GapExercise":
        n = self.text.count("___")
        if n == 0 or n != len(self.answers) or any(not a for a in self.answers):
            raise ValueError(f"exercise {self.id}: {n} gaps but {len(self.answers)} answer lists")
        return self


class ChoiceExercise(_ExerciseBase):
    """Pick one option (der/die/das, case, preposition...)."""

    type: Literal["choice"]
    text: str | None = None
    options: list[str] = Field(min_length=2)
    answer: int
    option_feedback: dict[int, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _answer_in_range(self) -> "ChoiceExercise":
        if not 0 <= self.answer < len(self.options):
            raise ValueError(f"exercise {self.id}: answer index out of range")
        return self


class OrderExercise(_ExerciseBase):
    """Satzbau: put the chunks in order."""

    type: Literal["order"]
    tokens: list[str] = Field(min_length=2)
    solutions: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _solutions_use_tokens(self) -> "OrderExercise":
        from deutsch_hub.checking import normalize

        bag = sorted(normalize(t).lower() for t in self.tokens)
        for s in self.solutions:
            parts = sorted(normalize(p).lower() for p in _split_solution(s, self.tokens))
            if parts != bag:
                raise ValueError(f"exercise {self.id}: solution '{s}' does not use exactly the tokens")
        return self


def _split_solution(solution: str, tokens: list[str]) -> list[str]:
    """Greedy split of a solution sentence back into the given chunks (longest first)."""
    rest = solution.strip().rstrip(".!?").strip()
    out: list[str] = []
    chunks = sorted(set(tokens), key=len, reverse=True)
    while rest:
        for c in chunks:
            if rest.lower().startswith(c.lower()) and (len(rest) == len(c) or rest[len(c)] in " ,"):
                out.append(c)
                rest = rest[len(c):].lstrip(" ,")
                break
        else:
            out.append(rest)  # will fail the comparison
            break
    return out


class TransformExercise(_ExerciseBase):
    """Rewrite a sentence (Präsens → Perfekt, Nominativ → Akkusativ...)."""

    type: Literal["transform"]
    source: str
    solutions: list[str] = Field(min_length=1)


Exercise = Annotated[
    Union[GapExercise, ChoiceExercise, OrderExercise, TransformExercise],
    Field(discriminator="type"),
]


# --------------------------------------------------------------------------- redemittel
class Redemittel(Strict):
    de: str
    es: str
    situation: str
    tone: Literal["formal", "neutral", "informal"] = "neutral"


# --------------------------------------------------------------------------- lessons / modules
class Lesson(Strict):
    id: Id
    title: str
    level: Level
    skills: list[Skill] = Field(min_length=1)
    summary: str
    grammar: str = "grammar.md"
    cheatsheet: str = "cheatsheet.md"
    exercises: list[Exercise] = Field(min_length=3)
    cards: list[Card] = Field(default_factory=list)
    redemittel: list[Redemittel] = Field(default_factory=list)


class Module(Strict):
    id: Id
    title: str
    level: Level
    description: str
    lessons: list[Id] = Field(min_length=1)


class RoadmapLevel(Strict):
    level: Level
    title: str
    goal: str
    exam: str
    modules: list[Id] = Field(default_factory=list)
    planned: list[str] = Field(default_factory=list)


class Roadmap(Strict):
    levels: list[RoadmapLevel]


# --------------------------------------------------------------------------- diagnostic
class DiagnosticQuestion(Strict):
    id: Id
    skill: Skill
    prompt: str
    text: str | None = None
    options: list[str] = Field(min_length=2)
    answer: int
    explanation: str

    @model_validator(mode="after")
    def _answer_in_range(self) -> "DiagnosticQuestion":
        if not 0 <= self.answer < len(self.options):
            raise ValueError(f"question {self.id}: answer index out of range")
        return self


class Diagnostic(Strict):
    id: Id
    title: str
    intro: str
    pass_threshold: float = Field(ge=0, le=1)
    questions: list[DiagnosticQuestion] = Field(min_length=5)


# --------------------------------------------------------------------------- library
class Illustration(Strict):
    file: str  # relative to the text folder, e.g. images/huhn.png
    caption: str
    credit: str
    license: str
    source_url: str
    after_paragraph: int = Field(ge=0)
    download_url: str | None = None  # fetched by `make images` when the file is not committed


class GlossEntry(Strict):
    """Curated, context-aware gloss. Wins over the offline dictionary."""

    surface: str  # the form as it appears in the text (case-insensitive match)
    lemma: str
    es: str
    gender: Gender | None = None
    plural: str | None = None
    note: str | None = None


class ComprehensionQuestion(Strict):
    q: str
    options: list[str] = Field(min_length=2)
    answer: int
    explanation: str | None = None


class LibraryText(Strict):
    id: Id
    title: str
    author: str
    level: Level
    kind: Literal["original", "adapted", "generated", "news", "imported"]
    license: str = Field(min_length=2)
    source_url: str = Field(pattern=r"^https?://")
    year: int | None = None
    description: str
    notes: str | None = None
    verse: bool = False
    paragraphs: list[str] = Field(min_length=1)
    illustrations: list[Illustration] = Field(default_factory=list)
    glossary: list[GlossEntry] = Field(default_factory=list)
    questions: list[ComprehensionQuestion] = Field(default_factory=list)

    @field_validator("paragraphs")
    @classmethod
    def _no_empty(cls, v: list[str]) -> list[str]:
        if any(not p.strip() for p in v):
            raise ValueError("empty paragraph")
        return v


# --------------------------------------------------------------------------- decks & sources
class Deck(Strict):
    id: Id
    title: str
    description: str
    cards: list[Card] = Field(min_length=1)


class Source(Strict):
    name: str
    url: str = Field(pattern=r"^https?://")
    levels: list[Level]
    license: str
    illustrated: bool
    usage: Literal["included", "link-only", "dictionary", "import", "purchase"]
    notes: str


class Sources(Strict):
    sources: list[Source]


# --------------------------------------------------------------------------- writing
class WritingTask(Strict):
    id: Id
    level: Level
    kind: Literal["email_formal", "email_informal", "opinion", "complaint", "description", "graph", "essay", "message"]
    title: str
    situation: str  # in Spanish: what is going on
    points: list[str] = Field(min_length=1)  # what the text must cover (German, like the exam)
    min_words: int = Field(ge=20)
    max_words: int
    redemittel: list[str] = Field(default_factory=list)
    data: str | None = None  # e.g. the numbers of a chart for a Grafikbeschreibung

    @model_validator(mode="after")
    def _range(self) -> "WritingTask":
        if self.max_words <= self.min_words:
            raise ValueError(f"task {self.id}: max_words must be > min_words")
        return self


class WritingSet(Strict):
    tasks: list[WritingTask] = Field(min_length=1)
