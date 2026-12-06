Busca y añade un texto al lector. Petición: $ARGUMENTS

1. Busca en la web un texto con licencia clara: dominio público (autor fallecido hace > 70 años; preferir de.wikisource.org) o Creative Commons que permita copiar. NUNCA copies textos con copyright sin licencia (nachrichtenleicht, DW, Projekt Gutenberg-DE → solo enlaces en `content/sources.yaml`).
2. Crea `content/library/<id>/text.yaml` (esquema `LibraryText`): `license` y `source_url` obligatorios, `level` realista, párrafos cortos, `verse: true` si es poesía.
3. Ilustraciones: solo de Wikimedia Commons en dominio público/CC; guarda autor, licencia, `source_url` y `download_url` (o el archivo en `images/`).
4. `glossary` con 15–30 palabras difíciles con traducción EN CONTEXTO (sustantivos con gender y plural) y 3–5 preguntas de comprensión.
5. Si el original es difícil para A2, crea además una adaptación propia (`kind: adapted`, licencia CC0) basada en el texto de dominio público.
6. `make images && make starter-dict && make validate && make test`.
