"""Download illustrations that are referenced by `download_url` but not committed.

    uv run --project backend python scripts/fetch_images.py

Only public-domain / freely licensed images listed in content/library/*/text.yaml are fetched.
Wikimedia asks for a descriptive User-Agent and a gentle request rate.
"""

from __future__ import annotations

import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from deutsch_hub.content.loader import load_content  # noqa: E402

UA = "deutsch-hub/0.1 (personal German study app; https://github.com/)"


def main() -> int:
    content = load_content()
    cache: dict[str, bytes] = {}
    fetched = failed = 0
    for tid, text in content.texts.items():
        for ill in text.illustrations:
            target = content.text_dirs[tid] / ill.file
            if target.exists() or not ill.download_url:
                continue
            try:
                if ill.download_url not in cache:
                    req = urllib.request.Request(ill.download_url, headers={"User-Agent": UA})
                    with urllib.request.urlopen(req, timeout=60) as r:
                        cache[ill.download_url] = r.read()
                    time.sleep(1)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(cache[ill.download_url])
                print(f"✓ {tid}/{ill.file}  ({ill.credit}, {ill.license})")
                fetched += 1
            except Exception as e:  # network errors are not fatal: the reader hides missing images
                print(f"✗ {tid}/{ill.file}: {e}")
                failed += 1
    print(f"Imágenes: {fetched} descargadas, {failed} con error.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
