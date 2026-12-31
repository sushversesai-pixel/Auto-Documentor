"""Application configuration and processing limits.

All values come from environment variables so that the same code runs in local
mode, in Docker, and in the public demo mode. Secrets are never stored here.
"""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path

VERSION = "2.0.1"
PRODUCT_NAME = "Auto Documenter"
TAGLINE = "From source code to living documentation."


def app_mode() -> str:
    mode = os.getenv("AUTODOC_MODE", "local").strip().lower()
    return mode if mode in {"local", "demo"} else "local"


def data_dir() -> Path:
    raw = os.getenv("AUTODOC_DATA_DIR")
    base = Path(raw) if raw else Path(__file__).resolve().parents[2] / "data"
    base.mkdir(parents=True, exist_ok=True)
    return base


def database_url() -> str:
    url = os.getenv("DATABASE_URL")
    if url:
        return url
    return f"sqlite:///{(data_dir() / 'autodoc.db').as_posix()}"


_EPHEMERAL_SECRET = secrets.token_urlsafe(32)


def secret_key() -> str:
    return os.getenv("AUTODOC_SECRET_KEY") or _EPHEMERAL_SECRET


def allowed_origins() -> list[str]:
    raw = os.getenv("AUTODOC_ALLOWED_ORIGINS", "")
    return [o.strip() for o in raw.split(",") if o.strip()]


def max_github_repo_kb() -> int:
    """Pre-clone size limit for GitHub repositories (GitHub API reports size in KB)."""
    raw = os.getenv("AUTODOC_MAX_REPO_MB", "150")
    try:
        mb = float(raw)
    except ValueError:
        mb = 150.0
    return max(1, int(mb * 1024))


def ai_config() -> dict:
    return {
        "enabled": os.getenv("AUTODOC_AI_ENABLED", "false").lower() == "true",
        "provider": os.getenv("AUTODOC_AI_PROVIDER", "ollama").lower(),
        "endpoint": os.getenv("AUTODOC_AI_ENDPOINT", "http://127.0.0.1:11434"),
        "model": os.getenv("AUTODOC_AI_MODEL", "llama3.1"),
        "consent": os.getenv("AUTODOC_AI_CONSENT", "false").lower() == "true",
        "timeout_seconds": float(os.getenv("AUTODOC_AI_TIMEOUT", "10")),
    }


@dataclass(frozen=True)
class Limits:
    max_zip_compressed_bytes: int = 25 * 1024 * 1024
    max_zip_uncompressed_bytes: int = 100 * 1024 * 1024
    max_zip_files: int = 1500
    max_file_bytes: int = 1024 * 1024
    max_files: int = 4000
    max_total_bytes: int = 80 * 1024 * 1024
    max_analysis_seconds: float = 60.0
    max_symbols_per_file: int = 500
    max_source_excerpt_chars: int = 1200
    max_diagram_nodes: int = 25
    max_worker_threads: int = 2
    max_jobs_per_session: int = 20


def limits() -> Limits:
    return Limits(
        max_analysis_seconds=float(os.getenv("AUTODOC_MAX_ANALYSIS_SECONDS", "60")),
        max_worker_threads=int(os.getenv("AUTODOC_MAX_WORKERS", "2")),
    )


# Hosts approved for repository downloads. Only public GitHub over HTTPS.
ALLOWED_GITHUB_HOSTS = {"github.com", "www.github.com"}
GITHUB_NAME_RE = r"^[A-Za-z0-9_.-]{1,100}$"
GITHUB_REF_RE = r"^[A-Za-z0-9._/-]{1,100}$"
