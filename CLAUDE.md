# Deutsch Hub — guía para Claude

App web local para llevar el alemán de **A2 a C1**: ruta por niveles, lecciones con 5 vistas, lector
interactivo de libros reales, flashcards con SRS e intercambio con Anki. Usuario: hispanohablante que
vive y trabaja en Alemania (técnico de fibra óptica), nivel A2 con lagunas de A1–A2, ya usa Anki.

## Convenciones
- **Código en inglés** (nombres de variables, funciones, tablas, columnas). **Textos de la UI en español.
  Contenido de estudio en alemán**, explicaciones en español.
- Separación estricta **código / contenido**: todo lo que se estudia vive en `/content` (YAML + Markdown)
  y se valida con esquemas Pydantic estrictos (`extra="forbid"`).
- **Regla de calidad del contenido:** cada enunciado se entiende a la primera. Si puede ser ambiguo, lleva
  un ejemplo o una pista. Cada ejercicio tiene `explanation` que dice la regla, no solo la respuesta.
- Sustantivos **siempre** con artículo (`gender`) y plural (`plural`, "—" si no tiene).
- **Licencias:** nunca se copia texto con copyright sin licencia. Cada texto lleva `license` y `source_url`.
  Dominio público → de.wikisource.org; ilustraciones → Wikimedia Commons (PD/CC). nachrichtenleicht, DW,
  Projekt Gutenberg-DE → solo enlaces en `content/sources.yaml`.
- Tras cualquier cambio: `make check` (validación + tests + build).

## Comandos
| | |
|---|---|
| `make install` | uv sync (incluye spaCy `de_core_news_sm`) + npm install + imágenes + build de la UI |
| `make start` | sirve todo en **http://127.0.0.1:8001** |
| `make dev` | API con recarga (:8001) + Vite (:5173) |
| `make dict` | diccionario completo desde kaikki.org (Wiktionary alemán, CC BY-SA) → `data/dictionary.db` |
| `make starter-dict` | regenera `content/dictionary/starter.jsonl` (solo palabras usadas en /content) |
| `make images` | descarga ilustraciones con `download_url` que no estén en el repo |
| `make validate` / `make test` / `make check` | calidad |

Slash commands en `.claude/commands/`: `/add-lesson`, `/add-reading`, `/add-vocab-deck`,
`/add-grammar-drill`, `/add-redemittel`, `/validate`.

## Arquitectura
```
backend/deutsch_hub/
  main.py            FastAPI: /api/* + sirve frontend/dist (SPA)
  config.py          rutas (DH_CONTENT_DIR, DH_DATA_DIR, DH_PORT…)
  content/schemas.py Pydantic: Lesson, Exercise (gap|choice|order|transform), Card, LibraryText, Diagnostic…
  content/loader.py  lee /content → objetos tipados (get_content() cacheado)
  content/validate.py  `validate-content`: esquemas + IDs únicos + archivos + licencias + roadmap
  checking.py        corrección con feedback (casi: mayúsculas/diéresis)
  db.py              SQLite data/progress.db (progreso, srs, user_cards, known_words, activity, settings)
  srs.py             SM-2 con 4 botones (again/hard/good/easy)
  cards.py           vista unificada de tarjetas de contenido + tarjetas del usuario
  nlp.py             spaCy: lema, POS, género, caso, verbos separables (dep=svp, tag=PTKVZ); caché JSON
  dictionary.py      SQLite de Wiktionary (entries + forms) / starter.jsonl; build() + lookup()
  reader.py          biblioteca, % conocidas, corrección de lemas con el índice de formas, lookup combinado
  diagnostic.py      puntuación por skill → plan de refuerzo (lecciones con ese skill)
  anki.py            export .txt (cabeceras Anki) y .apkg (genanki); import .apkg/.txt/.csv
frontend/src/        React + Vite + TS + Tailwind v4 (modo oscuro)
  pages/             Home (ruta), Diagnostic, Lesson (5 pestañas), Library, Reader, Review, Cards, Settings
  components/        Practice (4 tipos de ejercicio con atajos), ui
  lib/               api.ts (tipos), tts.ts (Web Speech API), settings.tsx
```
Lookup del lector: **glosario curado del texto** (traducción en contexto) > **diccionario offline**
(entries; si el lema de spaCy no existe, índice `forms`) > info de spaCy. La IA entra en la Fase 3.

## Estructura de /content
```
content/
  roadmap.yaml                         niveles → módulos (+ temas planificados)
  diagnostic/a1-a2.yaml                preguntas con `skill`
  modules/<module>/module.yaml         lista ordenada de lecciones
  modules/<module>/lessons/<lesson>/   lesson.yaml · grammar.md · cheatsheet.md
  library/<text>/text.yaml + images/   texto, ilustraciones, glosario, preguntas
  decks/*.yaml                         mazos globales (falsos amigos, errores típicos)
  dictionary/starter.jsonl             extracto CC BY-SA del Wiktionary (ver LICENSE.md)
  sources.yaml                         fuentes con licencia y uso (included/link-only/dictionary/import/purchase)
```
Skills del diagnóstico: `articles, cases_nom_acc, cases_dat, prepositions, separable_verbs, perfekt,
word_order, modal_verbs, adjective_endings`. Una lección con `skills: [x]` entra en el plan si `x` sale débil.

Ejemplo mínimo de ejercicio claro:
```yaml
- id: dat-gap-03
  type: gap
  prompt: "Completa con el pronombre en dativo."
  text: "Kannst du ___ helfen? (a mí)"
  answers: [[mir]]
  explanation: "helfen siempre con dativo: mir (no mich)."
```

## Estado del proyecto
**Fase 1 (MVP) — hecha (6 dic 2026)**
- Diagnóstico A1–A2 (28 preguntas, 7 skills) → plan de refuerzo.
- Módulo `a2-artikel-kasus`: 4 lecciones (género, Nom/Akk, Dativ, preposiciones), 54 ejercicios,
  49 tarjetas, 23 Redemittel. Mazos: falsos amigos (14) y errores típicos (10).
- Lector: Max und Moritz (1.er Streich, 6 dibujos de Busch), Bremer Stadtmusikanten original (ortografía
  modernizada) y adaptación A2 propia (CC0), ilustración de Ubbelohde vía `make images`.
  Color por género, palabras en estudio subrayadas, % conocidas, TTS, panel de palabra, +flashcard con
  la frase, «ya la sé», preguntas de comprensión.
- SRS SM-2, página de repaso con atajos (Espacio, 1–4), gestor de tarjetas, export .apkg/.txt, import.
- 31 tests en verde.

**Fase 2 — siguiente**
1. Repaso diario guiado (flashcards + 1 ejercicio de punto débil + fragmento de lectura), calendario.
2. Módulo A2 «Verben»: separables/inseparables, Perfekt (haben/sein), Satzbau (posición 2, TeKaMoLo,
   weil/dass/wenn), modales. Skills `separable_verbs`, `perfekt`, `word_order`, `modal_verbs`.
3. Importar libros propios (TXT/EPUB/PDF) a `data/user_library` y leerlos en el lector.
4. Más textos: Struwwelpeter, Rotkäppchen, Hänsel und Gretel (+ adaptaciones A2).

**Fase 3** — tutor IA (`.env`: ANTHROPIC_API_KEY u OPENAI_API_KEY): corrección de escritura con regla +
explicación + versión corregida; chat socrático; textos graduados sobre su vida en Alemania; errores
repetidos → mazo `errors`; fallback de traducción en el lector.

**Fases 4–6** — módulos B1, B2, C1 orientados a Goethe/telc.

Para retomar en otra sesión: leer este archivo, `make check`, y seguir con la Fase 2 en orden.
