"""Project storage, background jobs, and the analyze -> generate -> build pipeline."""
from __future__ import annotations

import logging
import os
import re
import shutil
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from ..core.config import app_mode, data_dir, limits
from ..generators.markdown import (
    generate_docs,
    page_sources,
    pages_for_display,
    source_hash_map,
)
from ..models.db import Job, Project, SessionLocal, utcnow
from . import ai
from .analyzer import analyze_repository
from .ingest import IngestError, clone_github, extract_zip
from .mkdocs_builder import build_site

logger = logging.getLogger("autodoc")

SAMPLES = ["sample-python", "sample-javascript", "sample-java"]
SAMPLES_DIR_NAME = os.getenv("AUTODOC_EXAMPLES_DIR", "")


def examples_dir() -> Path:
    if SAMPLES_DIR_NAME:
        return Path(SAMPLES_DIR_NAME)
    return Path(__file__).resolve().parents[3] / "examples"


def project_root(project_id: str) -> Path:
    return data_dir() / "projects" / project_id


def workspace_dir(project_id: str) -> Path:
    return project_root(project_id) / "source"


def docs_dir(project_id: str) -> Path:
    return project_root(project_id) / "docs"


def diagrams_dir(project_id: str) -> Path:
    return project_root(project_id) / "diagrams"


def manifest_path(project_id: str) -> Path:
    return project_root(project_id) / "manifest.json"


def upload_path(project_id: str) -> Path:
    return project_root(project_id) / "upload.zip"


def sanitize_filename(name: str, fallback: str = "project") -> str:
    clean = re.sub(r"[^A-Za-z0-9._-]+", "-", (name or "").strip()).strip("-._")
    return (clean or fallback)[:80]


def retention_hours() -> float:
    raw = os.getenv("AUTODOC_RETENTION_HOURS")
    if raw:
        try:
            return float(raw)
        except ValueError:
            pass
    return 24.0 if app_mode() == "demo" else 168.0


def cleanup_expired() -> int:
    """Delete projects (and their source, docs and sites) older than the retention window."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=retention_hours())
    removed = 0
    db = SessionLocal()
    try:
        for project in db.query(Project).all():
            updated = project.updated_at
            if updated is None:
                continue
            if updated.tzinfo is None:
                updated = updated.replace(tzinfo=timezone.utc)
            if updated < cutoff:
                _rmtree_force(project_root(project.id))
                db.delete(project)
                removed += 1
        db.commit()
    finally:
        db.close()
    return removed


def start_cleanup_thread(interval_seconds: float = 3600.0) -> threading.Event:
    """Run retention cleanup in a daemon thread so data expires without a restart."""
    stop = threading.Event()

    def _loop() -> None:
        while not stop.wait(interval_seconds):
            try:
                removed = cleanup_expired()
                if removed:
                    logger.info("Retention cleanup removed %d expired project(s).", removed)
            except Exception:
                logger.exception("Retention cleanup failed")

    threading.Thread(target=_loop, daemon=True, name="autodoc-cleanup").start()
    return stop


def _rmtree_force(path: Path) -> None:
    """Remove a directory tree, clearing read-only flags (common on Windows)."""
    import stat

    def _on_error(func, target, _exc_info):
        try:
            os.chmod(target, stat.S_IWRITE | stat.S_IREAD)
            func(target)
        except OSError:
            pass

    if path.exists():
        shutil.rmtree(path, onerror=_on_error)


def delete_project_files(project_id: str) -> None:
    root = project_root(project_id)
    base = (data_dir() / "projects").resolve()
    try:
        root.resolve().relative_to(base)
    except ValueError:
        return
    _rmtree_force(root)


def recover_interrupted_jobs() -> int:
    """Mark jobs that were running when the process stopped as failed."""
    db = SessionLocal()
    count = 0
    try:
        now = utcnow()
        for job in db.query(Job).filter(Job.status.in_(["pending", "running"])).all():
            job.status = "failed"
            job.error = "Job interrupted by a server restart. Start it again."
            job.finished_at = now
            count += 1
        for project in db.query(Project).filter(Project.status.in_(["pending", "analyzing"])).all():
            project.status = "failed"
            project.error = "Processing was interrupted by a server restart. Start it again."
        db.commit()
    finally:
        db.close()
    return count


_executor: ThreadPoolExecutor | None = None


def executor() -> ThreadPoolExecutor:
    global _executor
    if _executor is None:
        _executor = ThreadPoolExecutor(max_workers=limits().max_worker_threads, thread_name_prefix="autodoc")
    return _executor


def shutdown_executor(wait: bool = False) -> None:
    global _executor
    if _executor is not None:
        _executor.shutdown(wait=wait, cancel_futures=not wait)
        _executor = None


def create_project(
    db,
    session_id: str,
    *,
    name: str,
    source_type: str,
    source_url: str | None = None,
    settings: dict[str, Any] | None = None,
) -> Project:
    project = Project(
        id=str(uuid.uuid4()),
        session_id=session_id,
        name=name[:200],
        source_type=source_type,
        source_url=source_url,
        status="pending",
        settings=_normalize_settings(settings or {}),
        stats={},
        analysis=None,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def _normalize_settings(raw: dict[str, Any]) -> dict[str, Any]:
    excludes = raw.get("excludes") or []
    if isinstance(excludes, str):
        excludes = [e.strip() for e in excludes.split(",") if e.strip()]
    clean_excludes: list[str] = []
    for item in excludes[:50] if isinstance(excludes, list) else []:
        if isinstance(item, str):
            item = item.strip().strip("/\\")
            if item and len(item) <= 100 and ".." not in item and not os.path.isabs(item):
                clean_excludes.append(item)
    return {
        "excludes": sorted(set(clean_excludes)),
        "overwrite": bool(raw.get("overwrite", False)),
        "theme": raw.get("theme", "light") if raw.get("theme") in {"light", "dark"} else "light",
        "accent": raw.get("accent", "teal") if isinstance(raw.get("accent"), str) and re.match(r"^[a-z ]{3,20}$", raw.get("accent", "")) else "teal",
        "build_site": bool(raw.get("build_site", True)),
        "use_ai": bool(raw.get("use_ai", False)),
        "ai_consent": bool(raw.get("ai_consent", False)),
        "max_diagram_nodes": max(5, min(60, int(raw.get("max_diagram_nodes", 25) or 25))),
    }


def enqueue_job(db, project: Project, kind: str, payload: dict[str, Any] | None = None) -> Job:
    job = Job(id=str(uuid.uuid4()), project_id=project.id, kind=kind, status="pending", step="Queued", payload=payload or {})
    db.add(job)
    db.commit()
    db.refresh(job)
    future = executor().submit(_run_job, job.id)
    future.add_done_callback(lambda _f: None)
    return job


def _set_job(job_id: str, **fields: Any) -> None:
    db = SessionLocal()
    try:
        job = db.get(Job, job_id)
        if job:
            for key, value in fields.items():
                setattr(job, key, value)
            db.commit()
    finally:
        db.close()


def _run_job(job_id: str) -> None:
    db = SessionLocal()
    try:
        job = db.get(Job, job_id)
        if not job:
            return
        job.status = "running"
        job.started_at = utcnow()
        job.step = "Starting"
        job.progress = 5
        project = db.get(Project, job.project_id)
        if not project:
            raise RuntimeError("Project not found")
        project.status = "analyzing"
        project.error = None
        db.commit()
        payload = dict(job.payload or {})
        project_id = project.id
        kind = job.kind
        db.close()
        db = None
        try:
            if kind == "process":
                result = _process_project(project_id, payload)
            else:
                result = _regenerate_project(project_id, payload)
            _set_job(job_id, status="completed", progress=100, step="Completed", result=result, finished_at=utcnow())
        except IngestError as exc:
            _fail_project(project_id, exc.message)
            _set_job(job_id, status="failed", error=exc.message, step="Failed", finished_at=utcnow())
        except Exception as exc:  # Keep error details out of the client response.
            logger.exception("Job %s failed", job_id)
            message = f"Processing failed: {type(exc).__name__}"
            _fail_project(project_id, message)
            _set_job(job_id, status="failed", error=message, step="Failed", finished_at=utcnow())
    finally:
        if db is not None:
            db.close()


def _fail_project(project_id: str, message: str) -> None:
    db = SessionLocal()
    try:
        project = db.get(Project, project_id)
        if project:
            project.status = "failed"
            project.error = message
            db.commit()
    finally:
        db.close()


def _progress(job_id: str | None, project_id: str, progress: int, step: str) -> None:
    if job_id:
        _set_job(job_id, progress=progress, step=step)


def _current_job_for(project_id: str) -> str | None:
    db = SessionLocal()
    try:
        job = db.query(Job).filter(Job.project_id == project_id).order_by(Job.created_at.desc()).first()
        return job.id if job and job.status == "running" else None
    finally:
        db.close()


def _prepare_source(project: Project, payload: dict[str, Any]) -> tuple[Path, str | None]:
    root = project_root(project.id)
    workspace = workspace_dir(project.id)
    if workspace.exists():
        shutil.rmtree(workspace, ignore_errors=True)
    root.mkdir(parents=True, exist_ok=True)

    revision = project.revision
    if project.source_type == "sample":
        sample = payload.get("sample") or project.source_url or "sample-python"
        if sample not in SAMPLES:
            raise IngestError("Unknown sample project.")
        source = examples_dir() / sample
        if not source.is_dir():
            raise IngestError("The sample project is not available on the server.", 500)
        shutil.copytree(source, workspace, symlinks=False)
        revision = "bundled-sample"
    elif project.source_type == "github":
        clone_url, owner, repo = clone_github(project.source_url or "", payload.get("ref"), workspace)
        revision = _git_head(workspace) or revision
        db = SessionLocal()
        try:
            p = db.get(Project, project.id)
            if p:
                p.source_url = clone_url
                p.revision = revision
                db.commit()
        finally:
            db.close()
    elif project.source_type == "zip":
        archive = upload_path(project.id)
        if not archive.is_file():
            raise IngestError("The uploaded archive is no longer available. Upload it again.", 410)
        try:
            extract_zip(archive.read_bytes(), workspace, limits())
        finally:
            archive.unlink(missing_ok=True)
        revision = "zip-upload"
    else:
        raise IngestError("Unsupported source type.")
    return workspace, revision


def _git_head(workspace: Path) -> str | None:
    # clone_github removes .git, so the revision is captured before removal via marker file fallback.
    marker = workspace / ".autodoc-revision"
    if marker.is_file():
        rev = marker.read_text(encoding="utf-8", errors="replace").strip()[:64]
        marker.unlink(missing_ok=True)
        return rev
    return None


def _workspace_source_url(project: Project) -> str | None:
    return project.source_url if project.source_type == "github" else None


def _analyze_and_generate(project_id: str, payload: dict[str, Any], previous_manifest: dict[str, Any] | None, overwrite: bool, job_id: str | None = None) -> dict[str, Any]:
    db = SessionLocal()
    try:
        project = db.get(Project, project_id)
        if not project:
            raise RuntimeError("Project not found")
        name = project.name
        source_url = _workspace_source_url(project)
        revision = project.revision
        settings = _normalize_settings(project.settings or {})
        project_id_val = project.id
        db.close()
        db = None
    finally:
        if db is not None:
            db.close()

    workspace = workspace_dir(project_id_val)
    if not workspace.is_dir():
        raise IngestError("The project source is no longer available on the server. Import it again.", 410)

    _progress(job_id, project_id_val, 35, "Analyzing source code")
    analysis = analyze_repository(
        workspace,
        name,
        source_url=source_url,
        revision=revision,
        extra_excludes=set(settings.get("excludes", [])),
    )
    analysis_dict = analysis.to_dict()

    _progress(job_id, project_id_val, 60, "Generating documentation")
    ai_summaries: dict[str, str] = {}
    ai_notes: dict[str, Any] = {"used": False, "note": "AI assistance was not requested. Deterministic summaries were used."}
    if settings.get("use_ai"):
        ai_summaries, ai_notes = ai.enrich(analysis_dict, consent=bool(settings.get("ai_consent")), limit=25)

    ddir = docs_dir(project_id_val)
    result = generate_docs(
        analysis_dict,
        ddir,
        previous_manifest=previous_manifest,
        overwrite=overwrite,
        max_diagram_nodes=settings.get("max_diagram_nodes", 25),
        settings={k: settings[k] for k in ("theme", "accent", "excludes", "max_diagram_nodes")},
        ai_notes=ai_notes,
        ai_summaries=ai_summaries,
    )

    # Persist manifests and diagrams outside the docs directory.
    manifest = result["manifest"]
    manifest_path(project_id_val).write_text(__import__("json").dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    ddir_diagrams = diagrams_dir(project_id_val)
    if ddir_diagrams.exists():
        shutil.rmtree(ddir_diagrams, ignore_errors=True)
    ddir_diagrams.mkdir(parents=True, exist_ok=True)
    for name_d, source in result["diagrams"].items():
        safe_name = re.sub(r"[^a-z0-9-]", "", name_d.lower()) + ".mmd"
        (ddir_diagrams / safe_name).write_text(source + "\n", encoding="utf-8")

    _progress(job_id, project_id_val, 80, "Building documentation website")
    build = {"status": "skipped", "error": "Site build disabled in settings."}
    if settings.get("build_site", True):
        pages = sorted(result["pages"].keys())
        build = build_site(
            project_root(project_id_val), ddir, name, pages,
            theme=settings.get("theme", "light"), accent=settings.get("accent", "teal"),
        )
    if build.get("status") == "failed":
        analysis_dict.setdefault("warnings", []).append("MkDocs build failed: " + str(build.get("error", ""))[:300])

    _progress(job_id, project_id_val, 95, "Saving results")
    changes = result["changes"]
    health = result["health"]
    db = SessionLocal()
    try:
        project = db.get(Project, project_id_val)
        if project:
            project.status = "completed"
            project.error = None
            project.analysis = analysis_dict
            project.stats = analysis_dict["stats"]
            project.health = health
            project.changes = changes
            project.diagrams = result["diagrams"]
            project.manifest = manifest
            project.build = {k: v for k, v in build.items() if k != "path"}
            project.ai_notes = ai_notes
            project.revision = analysis_dict.get("revision") or project.revision
            db.commit()
    finally:
        db.close()
    return {
        "project_id": project_id_val,
        "status": "completed",
        "build": {k: v for k, v in build.items() if k != "path"},
        "changes": changes,
        "pages": sorted(result["pages"].keys()),
        "health_score": health.get("score"),
    }


def _process_project(project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    db = SessionLocal()
    try:
        project = db.get(Project, project_id)
        if not project:
            raise RuntimeError("Project not found")
        settings = _normalize_settings(project.settings or {})
        _progress(_current_job_for(project_id), project_id, 15, "Fetching repository")
        project = db.merge(project)
        db.expunge(project)
    finally:
        db.close()
    workspace, revision = _prepare_source(project, payload)
    if revision:
        db = SessionLocal()
        try:
            p = db.get(Project, project_id)
            if p:
                p.revision = revision
                db.commit()
        finally:
            db.close()
    return _analyze_and_generate(project_id, payload, previous_manifest=None, overwrite=settings.get("overwrite", False), job_id=_current_job_for(project_id))


def _regenerate_project(project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    db = SessionLocal()
    try:
        project = db.get(Project, project_id)
        if not project:
            raise RuntimeError("Project not found")
        settings = _normalize_settings(project.settings or {})
        previous = project.manifest
        if previous is None and manifest_path(project_id).is_file():
            import json
            previous = json.loads(manifest_path(project_id).read_text(encoding="utf-8"))
        overwrite = bool(payload.get("overwrite", settings.get("overwrite", False)))
        if "settings" in payload and isinstance(payload["settings"], dict):
            settings = _normalize_settings({**settings, **payload["settings"]})
            project.settings = settings
            db.commit()
    finally:
        db.close()
    return _analyze_and_generate(project_id, payload, previous_manifest=previous, overwrite=overwrite, job_id=_current_job_for(project_id))


def project_pages(project: Project) -> dict[str, str]:
    return pages_for_display(docs_dir(project.id), project.manifest)


def edit_page(project: Project, page: str, content: str) -> dict[str, Any]:
    """Save a user edit to a generated page. Returns the updated manifest."""
    ddir = docs_dir(project.id)
    target = (ddir / page).resolve()
    try:
        target.relative_to(ddir.resolve())
    except ValueError as exc:
        raise ValueError("Invalid page path") from exc
    if not page.endswith(".md") or not target.is_file():
        raise ValueError("Page not found")
    if len(content) > 500_000:
        raise ValueError("Page content is too large")
    target.write_text(content, encoding="utf-8")
    manifest = dict(project.manifest or {})
    pages = dict(manifest.get("pages", {}))
    meta = dict(pages.get(page, {}))
    meta["edited"] = True
    meta["generated"] = False
    meta["hash"] = __import__("hashlib").sha256(content.encode("utf-8")).hexdigest()
    pages[page] = meta
    manifest["pages"] = pages
    manifest_path(project.id).write_text(__import__("json").dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    return manifest


def reset_page(project: Project, page: str) -> dict[str, Any]:
    """Discard a user edit by regenerating all pages with overwrite=False after clearing the edit flag."""
    manifest = dict(project.manifest or {})
    pages = dict(manifest.get("pages", {}))
    if page in pages:
        meta = dict(pages[page])
        meta["edited"] = False
        pages[page] = meta
        manifest["pages"] = pages
    return manifest


def source_snapshot(project: Project) -> dict[str, Any]:
    """Return current source hash map for freshness calculations."""
    analysis = project.analysis or {}
    return source_hash_map(analysis)


def current_page_sources(project: Project, page: str) -> list[str]:
    return page_sources(page, project.analysis or {})
