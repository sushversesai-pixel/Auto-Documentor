"""Shared pytest fixtures. Sets an isolated data directory before app imports."""
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

_TMP = tempfile.mkdtemp(prefix="autodoc-tests-")
os.environ.setdefault("AUTODOC_DATA_DIR", _TMP)
os.environ.setdefault("AUTODOC_EXAMPLES_DIR", str(ROOT / "examples"))
os.environ.setdefault("AUTODOC_MODE", "local")
os.environ.setdefault("AUTODOC_AI_ENABLED", "false")
os.environ.setdefault("AUTODOC_SECRET_KEY", "test-secret-key-for-tests-only")

import pytest  # noqa: E402
from app.main import app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

EXAMPLES = ROOT / "examples"
HEADERS = {"X-Requested-With": "autodoc"}


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def isolated_client(tmp_path, monkeypatch):
    """A fresh browser session (own cookie jar) for isolation tests."""
    with TestClient(app) as c:
        yield c


def wait_for_job(client, project_id, headers=HEADERS, timeout=90.0):
    import time
    deadline = time.time() + timeout
    job = None
    while time.time() < deadline:
        job = client.get(f"/api/v1/projects/{project_id}/job").json()
        if job.get("status") in {"completed", "failed"}:
            return job
        time.sleep(0.3)
    return job
