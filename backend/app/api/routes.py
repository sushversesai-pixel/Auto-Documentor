"""REST API (v1) for Auto Documenter."""
from __future__ import annotations

import json
import re
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..core.config import PRODUCT_NAME, TAGLINE, VERSION, app_mode, limits
from ..models.db import Job, Project, get_db
from ..services import ai as ai_service
from ..services import projects as svc
from ..services.exports import export_zip
from ..services.ingest import IngestError, validate_github_url
from ..services.mkdocs_builder import build_site

router = APIRouter(prefix="/api/v1")

SUPPORTED_LANGUAGES = [
    {"language": "Python", "support": "deep", "parser": "Python standard library AST"},
    {"language": "JavaScript", "support": "static", "parser": "Pattern-based static analyzer"},
    {"language": "TypeScript", "support": "static", "parser": "Pattern-based static analyzer"},
    {"language": "Java", "support": "static", "parser": "Pattern-based static analyzer"},
    {"language": "Other languages", "support": "discovery only", "parser": "File discovery, no symbol analysis"},
]

SAMPLE_INFO = [
    {"id": "sample-python", "name": "Task Manager (Python)", "description": "Small FastAPI-style service with classes, functions, env configuration and documented and undocumented symbols.", "languages": ["Python"]},
    {"id": "sample-javascript", "name": "Inventory Client (JavaScript)", "description": "Small Express-style JavaScript project with classes, arrow functions, JSDoc and npm dependencies.", "languages": ["JavaScript"]},
    {"id": "sample-java", "name": "Order Service (Java)", "description": "Small Java service with inheritance, methods, Spring-style routes and Maven dependencies.", "languages": ["Java"]},
]


class GithubImport(BaseModel):
    url: str = Field(..., min_length=8, max_length=500)
    ref: str | None = Field(default=None, max_length=100)
    settings: dict[str, Any] = Field(default_factory=dict)


class SampleImport(BaseModel):
    sample: str
    settings: dict[str, Any] = Field(default_factory=dict)


class RegenerateRequest(BaseModel):
    overwrite: bool = False
    settings: dict[str, Any] | None = None


class PageEdit(BaseModel):
    content: str = Field(..., max_length=500_000)


def _session(request: Request) -> str:
    return getattr(request.state, "session_id", "")


def _owned(db: Session, project_id: str, request: Request) -> Project:
    project = db.get(Project, project_id)
    if not project or project.session_id != _session(request):
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _check_job_limit(db: Session, request: Request) -> None:
    active = (
        db.query(Job)
        .join(Project)
        .filter(Project.session_id == _session(request), Job.status.in_(["pending", "running"]))
        .count()
    )
    if active >= 2:
        raise HTTPException(status_code=429, detail="Two jobs are already running for this session. Wait for them to finish.")
    total = db.query(Project).filter(Project.session_id == _session(request)).count()
    if total >= limits().max_jobs_per_session:
        raise HTTPException(status_code=429, detail="Project limit reached for this session. Delete old projects first.")


def _latest_job(db: Session, project_id: str) -> dict[str, Any] | None:
    job = db.query(Job).filter(Job.project_id == project_id).order_by(Job.created_at.desc()).first()
    return job.to_dict() if job else None


def _detail(project: Project, db: Session) -> dict[str, Any]:
    analysis = project.analysis or {}
    stats = dict(project.stats or analysis.get("stats", {}))
    data = project.to_summary()
    data.update({
        "id": project.id,
        "settings": project.settings or {},
        "stats": stats,
        "analysis": {
            "languages": analysis.get("languages", {}),
            "files_by_language": analysis.get("files_by_language", {}),
            "dependencies": analysis.get("dependencies", []),
            "routes": analysis.get("routes", []),
            "config_vars": analysis.get("config_vars", []),
            "entry_points": analysis.get("entry_points", []),
            "warnings": analysis.get("warnings", []),
            "test_files": analysis.get("test_files", []),
            "excluded": analysis.get("excluded", {}),
            "redacted_files": analysis.get("redacted_files", 0),
            "analysis_seconds": analysis.get("analysis_seconds"),
            "files": [
                {"path": f["path"], "language": f["language"], "lines": f.get("lines", 0),
                 "analyzed": f.get("analyzed", False), "parse_status": f.get("parse_status", "ok"),
                 "error": f.get("error")}
                for f in analysis.get("files", [])[:2000]
            ],
            "modules": [
                {"path": m["path"], "language": m["language"], "module": m["module"],
                 "lines": m.get("lines", 0), "symbol_count": len(m.get("symbols", [])),
                 "route_count": len(m.get("routes", [])), "parse_status": m.get("parse_status", "ok")}
                for m in analysis.get("modules", [])[:1000]
            ],
        },
        "health": project.health or {},
        "changes": project.changes or {},
        "build": project.build or {},
        "ai_notes": project.ai_notes or {},
        "manifest_pages": (project.manifest or {}).get("pages", {}),
        "diagrams_available": sorted((project.diagrams or {}).keys()),
        "latest_job": _latest_job(db, project.id),
    })
    return data


@router.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "version": VERSION, "mode": app_mode()}


@router.get("/meta")
def meta() -> dict[str, Any]:
    lim = limits()
    return {
        "product": PRODUCT_NAME,
        "tagline": TAGLINE,
        "version": VERSION,
        "mode": app_mode(),
        "ai": ai_service.status(),
        "supported_languages": SUPPORTED_LANGUAGES,
        "limits": {
            "max_zip_mb": lim.max_zip_compressed_bytes // (1024 * 1024),
            "max_uncompressed_mb": lim.max_zip_uncompressed_bytes // (1024 * 1024),
            "max_zip_files": lim.max_zip_files,
            "max_file_kb": lim.max_file_bytes // 1024,
            "max_files": lim.max_files,
            "analysis_seconds": lim.max_analysis_seconds,
            "zip_upload": app_mode() != "demo",
        },
        "privacy": (
            "Uploaded source code is stored only for this browser session on the server and is "
            "deleted after the retention period or when you delete the project. "
            + ("Public demo mode keeps data for 24 hours. " if app_mode() == "demo" else "")
            + "No repository code is sent to third parties. AI assistance is optional and disabled by default."
        ),
    }


@router.get("/samples")
def samples() -> list[dict[str, Any]]:
    return SAMPLE_INFO


@router.get("/projects")
def list_projects(request: Request, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = (
        db.query(Project)
        .filter(Project.session_id == _session(request))
        .order_by(Project.created_at.desc())
        .limit(50)
        .all()
    )
    out = []
    for p in rows:
        item = p.to_summary()
        item["languages"] = (p.stats or {}).get("files_by_language", {})
        item["latest_job"] = _latest_job(db, p.id)
        out.append(item)
    return out


@router.post("/projects/github", status_code=202)
def import_github(body: GithubImport, request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    try:
        clone_url, owner, repo = validate_github_url(body.url)
    except IngestError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    if body.ref is not None:
        try:
            from ..services.ingest import validate_ref
            validate_ref(body.ref)
        except IngestError as exc:
            raise HTTPException(status_code=400, detail=exc.message) from exc
    _check_job_limit(db, request)
    project = svc.create_project(
        db, _session(request), name=repo, source_type="github", source_url=clone_url, settings=body.settings,
    )
    project.source_url = body.url.strip()
    db.commit()
    job = svc.enqueue_job(db, project, "process", {"ref": body.ref})
    return {"project_id": project.id, "job": job.to_dict()}


@router.post("/projects/sample", status_code=202)
def import_sample(body: SampleImport, request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    if body.sample not in svc.SAMPLES:
        raise HTTPException(status_code=400, detail="Unknown sample project.")
    _check_job_limit(db, request)
    info = next((s for s in SAMPLE_INFO if s["id"] == body.sample), None)
    project = svc.create_project(
        db, _session(request), name=info["name"] if info else body.sample,
        source_type="sample", source_url=body.sample, settings=body.settings,
    )
    job = svc.enqueue_job(db, project, "process", {"sample": body.sample})
    return {"project_id": project.id, "job": job.to_dict()}


@router.post("/projects/zip", status_code=202)
async def import_zip(
    request: Request,
    file: UploadFile = File(...),
    settings: str = Form("{}"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if app_mode() == "demo":
        raise HTTPException(
            status_code=403,
            detail="ZIP upload is disabled in public demo mode to protect shared resources. Use the sample projects or a public GitHub repository. ZIP upload works in local mode.",
        )
    try:
        parsed_settings = json.loads(settings or "{}")
        if not isinstance(parsed_settings, dict):
            raise ValueError
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid settings payload.") from exc
    filename = (file.filename or "upload.zip").replace("\\", "/").split("/")[-1]
    if not filename.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Only .zip archives are accepted.")
    lim = limits()
    _check_job_limit(db, request)
    name = re.sub(r"\.zip$", "", filename, flags=re.IGNORECASE)[:120] or "uploaded-project"
    project = svc.create_project(db, _session(request), name=name, source_type="zip", settings=parsed_settings)
    archive = svc.upload_path(project.id)
    archive.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    try:
        with archive.open("wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > lim.max_zip_compressed_bytes:
                    raise HTTPException(status_code=413, detail=f"The archive exceeds the {lim.max_zip_compressed_bytes // (1024 * 1024)} MB limit.")
                out.write(chunk)
    except HTTPException:
        archive.unlink(missing_ok=True)
        db.delete(project)
        db.commit()
        raise
    if total == 0:
        archive.unlink(missing_ok=True)
        db.delete(project)
        db.commit()
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    job = svc.enqueue_job(db, project, "process", {})
    return {"project_id": project.id, "job": job.to_dict()}


@router.get("/projects/{project_id}")
def get_project(project_id: str, request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    return _detail(_owned(db, project_id, request), db)


@router.get("/projects/{project_id}/job")
def get_latest_job(project_id: str, request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    _owned(db, project_id, request)
    job = _latest_job(db, project_id)
    if not job:
        raise HTTPException(status_code=404, detail="No job found for this project")
    return job


@router.get("/projects/{project_id}/jobs")
def list_jobs(project_id: str, request: Request, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    _owned(db, project_id, request)
    jobs = db.query(Job).filter(Job.project_id == project_id).order_by(Job.created_at.desc()).limit(20).all()
    return [j.to_dict() for j in jobs]


@router.get("/projects/{project_id}/docs")
def list_docs(project_id: str, request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    project = _owned(db, project_id, request)
    pages = svc.project_pages(project)
    manifest_pages = (project.manifest or {}).get("pages", {})
    items = []
    for path in sorted(pages):
        meta = manifest_pages.get(path, {})
        title = path.rsplit("/", 1)[-1][:-3]
        for line in pages[path].splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
                break
        items.append({
            "path": path,
            "title": title,
            "edited": bool(meta.get("edited")),
            "generated": bool(meta.get("generated", True)),
            "size": len(pages[path]),
        })
    return {"pages": items, "count": len(items)}


def _valid_page(project: Project, page: str) -> str:
    page = page.replace("\\", "/").lstrip("/")
    if ".." in page.split("/") or not page.endswith(".md"):
        raise HTTPException(status_code=400, detail="Invalid page path")
    manifest_pages = (project.manifest or {}).get("pages", {})
    if page not in manifest_pages:
        raise HTTPException(status_code=404, detail="Page not found")
    return page


@router.get("/projects/{project_id}/docs/{page:path}")
def get_doc(project_id: str, page: str, request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    project = _owned(db, project_id, request)
    page = _valid_page(project, page)
    ddir = svc.docs_dir(project.id)
    target = (ddir / page).resolve()
    try:
        target.relative_to(ddir.resolve())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid page path") from exc
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Page not found")
    meta = (project.manifest or {}).get("pages", {}).get(page, {})
    return {
        "path": page,
        "content": target.read_text(encoding="utf-8", errors="replace"),
        "edited": bool(meta.get("edited")),
        "generated": bool(meta.get("generated", True)),
        "sources": meta.get("sources", []),
    }


@router.put("/projects/{project_id}/docs/{page:path}")
def put_doc(project_id: str, page: str, body: PageEdit, request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    project = _owned(db, project_id, request)
    page = _valid_page(project, page)
    try:
        manifest = svc.edit_page(project, page, body.content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    project.manifest = manifest
    project.build = {"status": "stale", "error": "Documentation was edited. Rebuild or export to include the change."}
    db.commit()
    return {"path": page, "saved": True, "edited": True, "build": project.build}


@router.post("/projects/{project_id}/regenerate", status_code=202)
def regenerate(project_id: str, body: RegenerateRequest, request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    project = _owned(db, project_id, request)
    running = (
        db.query(Job)
        .filter(Job.project_id == project.id, Job.status.in_(["pending", "running"]))
        .count()
    )
    if running:
        raise HTTPException(status_code=409, detail="A job is already running for this project.")
    _check_job_limit(db, request)
    project.status = "analyzing"
    project.error = None
    db.commit()
    payload: dict[str, Any] = {"overwrite": body.overwrite}
    if body.settings:
        project.settings = svc._normalize_settings({**(project.settings or {}), **body.settings})
        db.commit()
        payload["settings"] = project.settings
    job = svc.enqueue_job(db, project, "regenerate", payload)
    return {"project_id": project.id, "job": job.to_dict()}


@router.get("/projects/{project_id}/architecture")
def architecture(project_id: str, request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    project = _owned(db, project_id, request)
    return {"diagrams": project.diagrams or {}, "available": sorted((project.diagrams or {}).keys())}


@router.get("/projects/{project_id}/diagrams/{name}")
def diagram_source(project_id: str, name: str, request: Request, db: Session = Depends(get_db)) -> Response:
    project = _owned(db, project_id, request)
    diagrams = project.diagrams or {}
    if name not in diagrams:
        raise HTTPException(status_code=404, detail="Diagram not found")
    safe = re.sub(r"[^a-z0-9-]", "", name.lower())
    return Response(
        content=diagrams[name] + "\n",
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{safe}.mmd"'},
    )


@router.get("/projects/{project_id}/health")
def project_health(project_id: str, request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    project = _owned(db, project_id, request)
    return project.health or {}


@router.get("/projects/{project_id}/export/{kind}")
def export(project_id: str, kind: str, request: Request, format: str = "json", db: Session = Depends(get_db)) -> Response:
    project = _owned(db, project_id, request)
    if kind not in {"markdown", "mkdocs", "site", "diagrams", "health", "all"}:
        raise HTTPException(status_code=400, detail="Unsupported export type")
    if kind == "site":
        site = svc.project_root(project.id) / "site"
        build = project.build or {}
        if build.get("status") != "ok" or not (site / "index.html").is_file():
            pages = sorted(svc.project_pages(project).keys())
            settings = project.settings or {}
            result = build_site(
                svc.project_root(project.id), svc.docs_dir(project.id), project.name, pages,
                theme=settings.get("theme", "light"), accent=settings.get("accent", "teal"),
            )
            project.build = {k: v for k, v in result.items() if k != "path"}
            db.commit()
            if result.get("status") != "ok":
                raise HTTPException(status_code=500, detail="The documentation website could not be built: " + str(result.get("error", ""))[:500])
    data_for_export = {
        "id": project.id, "name": project.name, "health": project.health or {},
        "manifest": project.manifest or {}, "settings": project.settings or {},
    }
    try:
        payload, filename, media = export_zip(data_for_export, kind, format=format)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not filename:
        raise HTTPException(status_code=404, detail="Nothing to export")
    return Response(
        content=payload, media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/projects/{project_id}")
def delete_project(project_id: str, request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    project = _owned(db, project_id, request)
    running = db.query(Job).filter(Job.project_id == project.id, Job.status.in_(["pending", "running"])).count()
    if running:
        raise HTTPException(status_code=409, detail="A job is running for this project. Try again when it finishes.")
    pid = project.id
    db.delete(project)
    db.commit()
    svc.delete_project_files(pid)
    return {"deleted": pid}
