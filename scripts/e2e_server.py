"""Start the app for end-to-end tests with an isolated data directory."""
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "e2e-data"
BACKEND = ROOT / "backend"

os.environ["AUTODOC_DATA_DIR"] = str(DATA)
os.environ["AUTODOC_MODE"] = "local"
os.environ["AUTODOC_EXAMPLES_DIR"] = str(ROOT / "examples")
os.environ.setdefault("AUTODOC_SECRET_KEY", "e2e-only-secret")
os.environ["AUTODOC_FRONTEND_DIST"] = str(ROOT / "frontend" / "dist")

if "--clean" in sys.argv:
    shutil.rmtree(DATA, ignore_errors=True)

sys.path.insert(0, str(BACKEND))
import uvicorn  # noqa: E402

if __name__ == "__main__":
    port = int(os.getenv("AUTODOC_E2E_PORT", "8000"))
    uvicorn.run("app.main:app", host="127.0.0.1", port=port, app_dir=str(BACKEND), log_level="warning")
