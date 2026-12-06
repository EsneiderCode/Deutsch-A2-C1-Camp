# Deutsch Hub 🇩🇪

App web local para pasar del alemán **A2 a C1**: sesión diaria, ruta A2→C1 con 22 lecciones,
diagnósticos, **lector interactivo** (libros de dominio público ilustrados, tus EPUB/PDF y textos generados),
escritura corregida por IA, tutor socrático y flashcards SM-2 compatibles con **Anki**.

Para la IA (corrección, tutor, textos a tu nivel) pon `ANTHROPIC_API_KEY=…` u `OPENAI_API_KEY=…` en `.env`.

## Arranque
Requisitos: [uv](https://docs.astral.sh/uv/), Node 20+.

```bash
make install   # backend + spaCy alemán + frontend + ilustraciones
make start     # http://127.0.0.1:8001
make dict      # opcional (recomendado): diccionario completo de Wiktionary, ~4 min
```

`make help` lista el resto (`dev`, `validate`, `test`, `check`…). Guía técnica y estado: [CLAUDE.md](CLAUDE.md).

## Licencias del contenido
- Código: tuyo.
- Textos: dominio público (Wikisource) o adaptaciones propias (CC0). Cada texto indica `license` y `source_url`.
- Ilustraciones: Wikimedia Commons, dominio público (Wilhelm Busch, Otto Ubbelohde).
- Diccionario: Wiktionary vía kaikki.org, CC BY-SA 4.0 (ver `content/dictionary/LICENSE.md`).
