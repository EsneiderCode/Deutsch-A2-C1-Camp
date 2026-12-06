"""Build data/dictionary.db from the German Wiktionary extract on kaikki.org.

    uv run --project backend python scripts/build_dictionary.py            # stream from kaikki.org (~3 GB, a few minutes)
    uv run --project backend python scripts/build_dictionary.py file.jsonl # from a local download
    ... --limit 20000                                                       # quick partial build for testing

Data: Wiktionary contributors, CC BY-SA 4.0 — https://kaikki.org/dewiktionary/
"""

from __future__ import annotations

import argparse
import itertools
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from deutsch_hub import config  # noqa: E402
from deutsch_hub.dictionary import KAIKKI_URL, build, iter_jsonl  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("source", nargs="?", default=KAIKKI_URL)
    ap.add_argument("--limit", type=int, default=0, help="only read the first N lines")
    ap.add_argument("--out", type=Path, default=config.DICT_PATH)
    args = ap.parse_args()

    t0 = time.time()
    if args.source.startswith("http"):
        print(f"Descargando en streaming {args.source} …")
        req = urllib.request.Request(args.source, headers={"User-Agent": "deutsch-hub/0.1 (personal study app)"})
        stream = urllib.request.urlopen(req, timeout=60)
    else:
        stream = open(args.source, "rb")
    lines = itertools.islice(stream, args.limit) if args.limit else stream
    n = build(iter_jsonl(lines), args.out)
    print(f"✓ {n:,} entradas en {args.out} ({time.time() - t0:.0f}s). Licencia de los datos: CC BY-SA 4.0 (Wiktionary).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
