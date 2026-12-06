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
  reader.py          biblioteca unificada (repo + libros propios por partes), % conocidas, progreso de lectura, lookup
  userlib.py         importar EPUB/PDF/TXT y guardar textos generados (data/user_library)
  daily.py           sesión diaria, punto débil, nivel de trabajo, historial y rachas
  ai.py              proveedor Claude/OpenAI (httpx), extract_json, set_provider() para tests
  tutor.py           corrección de escritura, errores → tarjetas, tutor socrático, textos graduados, lookup IA
  diagnostic.py      puntuación por skill → plan de refuerzo (lecciones con ese skill)
  anki.py            export .txt (cabeceras Anki) y .apkg (genanki); import .apkg/.txt/.csv
frontend/src/        React + Vite + TS + Tailwind v4 (modo oscuro)
  pages/             Daily (Hoy), Home (Ruta), Diagnostic, Lesson, Library, Reader, Review, Writing, Cards, History, Settings
  components/        Practice (4 tipos de ejercicio con atajos), TutorChat, ui
  lib/               api.ts (tipos), tts.ts (Web Speech API), settings.tsx
```
Lookup del lector: **glosario curado del texto** (traducción en contexto) > **diccionario offline**
(entries; si el lema de spaCy no existe, índice `forms`) > info de spaCy > botón «Preguntar a la IA».

## Estructura de /content
```
content/
  roadmap.yaml                         niveles → módulos (+ temas planificados)
  diagnostic/a1-a2.yaml                preguntas con `skill`
  modules/<module>/module.yaml         lista ordenada de lecciones
  modules/<module>/lessons/<lesson>/   lesson.yaml · grammar.md · cheatsheet.md
  library/<text>/text.yaml + images/   texto, ilustraciones, glosario, preguntas
  decks/*.yaml                         mazos globales (falsos amigos, errores típicos)
  writing/tasks.yaml                   tareas de escritura A2–C1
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

## Estado del proyecto (6 dic 2026): aplicación completa
- **Hoy** (`/`): sesión diaria de ~20–30 min = tarjetas pendientes + 5 ejercicios del punto débil
  (plan del diagnóstico → lección con peor % → siguiente lección) + fragmento de ~220 palabras del texto
  en curso de tu nivel. Racha, calendario y totales en **Historial**.
- **Ruta**: 5 módulos, 22 lecciones (A2 ×8, B1 ×6, B2 ×4, C1 ×4), 231 ejercicios, ~190 tarjetas, Redemittel.
- **Diagnósticos**: A1–A2 (28 preguntas) y B1–C1 (24); opciones barajadas en el servidor.
- **Lector**: 8 textos (Busch, Grimm original y A2, Rotkäppchen A2, Struwwelpeter, Kafka, 2 propios sobre
  la vida en Alemania) + libros propios EPUB/PDF/TXT divididos en partes + textos generados por IA.
  Progreso de lectura por texto, búsqueda con IA en contexto, tutor de lectura.
- **Escritura**: 10 tareas tipo examen A2–C1; corrección IA con regla + explicación + versión corregida y
  mejorada; los errores con la misma regla ≥ 2 veces se convierten en tarjetas del mazo «Mis errores».
- **Tutor socrático** flotante en ejercicios, escritura y lector (nunca da la solución; recibe la solución
  en el prompt de sistema para guiar bien).
- IA: `ANTHROPIC_API_KEY` (modelo `ANTHROPIC_MODEL`, por defecto claude-sonnet-5-5) u `OPENAI_API_KEY`
  (`OPENAI_MODEL`) en `.env`. Sin key, todo funciona salvo corrección, tutor, generación y lookup IA.
- 44 tests (IA con proveedor falso en `tests/test_ai.py`).

Para ampliar: más lecciones con `/add-lesson`, más textos con `/add-reading`, más tareas en
`content/writing/tasks.yaml` (esquema `WritingTask`). Tras cambiar textos, `make starter-dict`.
