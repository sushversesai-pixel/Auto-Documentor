"""FastAPI application entry point. Serves the API and the built frontend."""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .api.routes import router as api_router
from .core.config import PRODUCT_NAME, VERSION, allowed_origins, app_mode
from .models.db import init_db
from .security.session import COOKIE_NAME, ensure_session
from .services import projects as project_service

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("autodoc")

CSP_APP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; font-src 'self' data:; connect-src 'self'; "
    "object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    interrupted = project_service.recover_interrupted_jobs()
    removed = project_service.cleanup_expired()
    logger.info("Auto Documenter %s started (mode=%s). Recovered %d interrupted job(s), removed %d expired project(s).",
                VERSION, app_mode(), interrupted, removed)
    cleanup_stop = project_service.start_cleanup_thread()
    try:
        yield
    finally:
        cleanup_stop.set()
        project_service.shutdown_executor(wait=False)


app = FastAPI(
    title=f"{PRODUCT_NAME} API",
    version=VERSION,
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)

origins = allowed_origins()
if origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type", "X-Requested-With"],
    )


@app.middleware("http")
async def security_and_session(request: Request, call_next):
    path = request.url.path
    # CSRF: state-changing API calls must carry the custom header. Cross-site forms cannot set it.
    if request.method in {"POST", "PUT", "DELETE", "PATCH"} and path.startswith("/api/"):
        if request.headers.get("x-requested-with") != "autodoc":
            return JSONResponse({"detail": "Missing required X-Requested-With header."}, status_code=403)
        origin = request.headers.get("origin")
        if origin:
            host = request.headers.get("host", "")
            if origin.split("://", 1)[-1] != host:
                return JSONResponse({"detail": "Cross-origin requests are not allowed."}, status_code=403)

    ensure_session(request, JSONResponse({}))
    response = await call_next(request)
    # The session middleware may have generated a new token before the handler ran.
    new_token = getattr(request.state, "session_token", None)
    if new_token and COOKIE_NAME not in request.cookies:
        response.set_cookie(
            COOKIE_NAME, new_token,
            httponly=True, samesite="lax",
            secure=request.url.scheme == "https",
            max_age=60 * 60 * 24 * 7, path="/",
        )
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if path.startswith("/api/") and not path.startswith("/api/docs"):
        response.headers.setdefault("Cache-Control", "no-store")
    else:
        response.headers.setdefault("Content-Security-Policy", CSP_APP)
    return response


app.include_router(api_router)


def frontend_dist() -> Path:
    raw = os.getenv("AUTODOC_FRONTEND_DIST")
    if raw:
        return Path(raw)
    return Path(__file__).resolve().parents[2] / "frontend" / "dist"


_dist = frontend_dist()
if (_dist / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
def serve_frontend(full_path: str):
    if full_path.startswith("api/") or full_path == "api":
        return JSONResponse({"detail": "Not found"}, status_code=404)
    dist = frontend_dist()
    if full_path:
        candidate = (dist / full_path).resolve()
        try:
            candidate.relative_to(dist.resolve())
        except ValueError:
            candidate = None
        if candidate and candidate.is_file():
            return FileResponse(candidate)
    index = dist / "index.html"
    if index.is_file():
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
    return JSONResponse({
        "product": PRODUCT_NAME,
        "version": VERSION,
        "message": "Frontend is not built. Run 'npm run build' in frontend/, or use the Vite dev server on port 5173.",
    })
