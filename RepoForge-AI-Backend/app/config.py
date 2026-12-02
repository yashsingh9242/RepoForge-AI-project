"""Central runtime configuration (reads environment / .env once)."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR / ".env")

WORKSPACE_DIR = BASE_DIR / "workspace"
MEDIA_DIR = Path(os.getenv("MEDIA_DIR", WORKSPACE_DIR / "media"))
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", WORKSPACE_DIR / "repoforge.db"))

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
if OPENAI_API_KEY.startswith("replace_with"):
    OPENAI_API_KEY = ""
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
OPENAI_IMAGE_MODEL = os.getenv("OPENAI_IMAGE_MODEL", "gpt-image-1")
OPENAI_VISION_MODEL = os.getenv("OPENAI_VISION_MODEL", "gpt-4o")

# "procedural" (default, offline, exact ground truth) or "openai"
IMAGE_PROVIDER = os.getenv("IMAGE_PROVIDER", "procedural").lower()
SEED_DEMO = os.getenv("SEED_DEMO", "true").lower() in {"1", "true", "yes"}
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")

CORS_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
    ).split(",")
    if o.strip()
]
