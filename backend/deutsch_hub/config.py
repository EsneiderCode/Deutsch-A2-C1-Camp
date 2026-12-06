"""Paths and settings. Everything is local; override with env vars if needed."""

from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CONTENT_DIR = Path(os.environ.get("DH_CONTENT_DIR", REPO_ROOT / "content"))
DATA_DIR = Path(os.environ.get("DH_DATA_DIR", REPO_ROOT / "data"))
FRONTEND_DIST = Path(os.environ.get("DH_FRONTEND_DIST", REPO_ROOT / "frontend" / "dist"))
DB_PATH = DATA_DIR / "progress.db"
DICT_PATH = DATA_DIR / "dictionary.db"
CACHE_DIR = DATA_DIR / "cache"
USER_LIBRARY_DIR = DATA_DIR / "user_library"
HOST = os.environ.get("DH_HOST", "127.0.0.1")
PORT = int(os.environ.get("DH_PORT", "8001"))


def load_dotenv() -> None:
    """Tiny .env reader (no extra dependency). Existing env vars win."""
    env = REPO_ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
