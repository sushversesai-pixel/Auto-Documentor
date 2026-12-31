import os
import shutil
import tempfile
import subprocess
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends, BackgroundTasks
# pyrefly: ignore [missing-import]
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

from models.database import get_db
from models.models import Repository, DocumentationTask
from core.processor import DocProcessor
from core.builder import MkDocsBuilder

router = APIRouter()

_BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _safe_remove_source(local_path: str) -> bool:
    """Remove clone/upload dirs only under storage/repos or temp_uploads."""
    if not local_path or not os.path.isdir(local_path):
        return False
    abs_path = os.path.abspath(local_path)
    allowed = [
        os.path.abspath(os.path.join(_BACKEND_ROOT, "storage", "repos")),
        os.path.abspath(os.path.join(_BACKEND_ROOT, "temp_uploads")),
    ]
    for prefix in allowed:
        if abs_path == prefix or abs_path.startswith(prefix + os.sep):
            shutil.rmtree(abs_path, ignore_errors=True)
            return True
    return False

class GithubRequest(BaseModel):
    repo_url: str
    ai_model: str = "gemini"

class CloneRequest(BaseModel):
    url: str

@router.post("/clone")
async def clone_repo(request: CloneRequest, db: Session = Depends(get_db)):
    if not request.url:
        raise HTTPException(status_code=400, detail="Repository URL is required")
    
    # Create persistent storage directory
    storage_dir = os.path.join(os.getcwd(), "storage", "repos")
    os.makedirs(storage_dir, exist_ok=True)
    
    project_name = request.url.split("/")[-1].replace(".git", "")
    repo_path = os.path.join(storage_dir, f"{project_name}_{int(datetime.now().timestamp())}")
    
    try:
        # Clone the repo
        print(f"Cloning {request.url} into {repo_path}...")
        result = subprocess.run(
            ["git", "clone", "--depth", "1", request.url, repo_path],
            capture_output=True,
            text=True,
            shell=True if os.name == 'nt' else False
        )
        
        if result.returncode != 0:
            error_msg = result.stderr if result.stderr else result.stdout
            raise HTTPException(status_code=400, detail=f"Git Error: {error_msg}")
            
        # Process project
        processor = DocProcessor(repo_path)
        results = await processor.process_project()
        
        # Save to DB (Handle duplicates)
        repo = db.query(Repository).filter(Repository.url == request.url).first()
        if repo:
            repo.local_path = repo_path
            repo.name = project_name
        else:
            repo = Repository(name=project_name, url=request.url, local_path=repo_path)
            db.add(repo)
        
        db.commit()
        db.refresh(repo)
        
        site_slug = os.path.basename(repo_path.rstrip("/\\"))
        task = DocumentationTask(
            repository_id=repo.id,
            status="COMPLETED",
            files_scanned=results["stats"]["total_files"],
            docs_generated=results["stats"]["supported_files"],
            coverage_percentage=results["stats"]["coverage"],
            site_slug=site_slug,
        )
        db.add(task)
        db.commit()
        
        return {"status": "success", "message": "Repository cloned and processed", "data": results}
            
    except HTTPException:
        # If git clone failed, we might have an empty dir
        if os.path.exists(repo_path):
            shutil.rmtree(repo_path, ignore_errors=True)
        raise
    except Exception as e:
        if os.path.exists(repo_path):
            shutil.rmtree(repo_path, ignore_errors=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/upload")
async def process_file_upload(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    # For a "single" file, we'll create a temporary workspace
    upload_dir = "temp_uploads"
    os.makedirs(upload_dir, exist_ok=True)
    
    workspace = os.path.join(upload_dir, f"{file.filename}_{int(datetime.now().timestamp())}")
    os.makedirs(workspace, exist_ok=True)
    file_path = os.path.join(workspace, file.filename)
    
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save uploaded file: {str(e)}")
    
    # Process
    processor = DocProcessor(workspace)
    results = await processor.process_project()
    
    # Save to DB (Handle duplicates)
    repo_name = file.filename
    repo_url = f"upload://{repo_name}_{int(datetime.now().timestamp())}"
    
    repo = db.query(Repository).filter(Repository.url == repo_url).first()
    if repo:
        repo.local_path = workspace
        repo.name = repo_name
    else:
        repo = Repository(name=repo_name, url=repo_url, local_path=workspace)
        db.add(repo)
    
    db.commit()
    db.refresh(repo)
    
    site_slug = os.path.basename(workspace.rstrip("/\\"))
    task = DocumentationTask(
        repository_id=repo.id,
        status="COMPLETED",
        files_scanned=results["stats"]["total_files"],
        docs_generated=results["stats"]["supported_files"],
        coverage_percentage=results["stats"]["coverage"],
        site_slug=site_slug,
    )
    db.add(task)
    db.commit()
    
    return {"status": "success", "data": results}

@router.get("/history")
async def get_history(db: Session = Depends(get_db)):
    tasks = db.query(DocumentationTask).join(Repository).order_by(DocumentationTask.created_at.desc()).all()
    rows = []
    for t in tasks:
        lp = t.repository.local_path or ""
        site_slug = t.site_slug or (
            os.path.basename(lp.rstrip("/\\")) if lp else t.repository.name
        )
        rows.append(
            {
                "id": t.id,
                "project_name": t.repository.name,
                "site_slug": site_slug,
                "status": t.status,
                "coverage": t.coverage_percentage,
                "created_at": t.created_at,
            }
        )
    return rows


@router.delete("/tasks/{task_id}")
async def delete_documentation_task(task_id: int, db: Session = Depends(get_db)):
    """Remove generated MkDocs output for this task, delete the task row, and clean up repo/source when safe."""
    task = db.query(DocumentationTask).filter(DocumentationTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    repo = task.repository
    repo_id = task.repository_id
    lp = repo.local_path or ""
    site_slug = task.site_slug or (
        os.path.basename(lp.rstrip("/\\")) if lp else None
    )
    if not site_slug:
        raise HTTPException(status_code=400, detail="Cannot resolve documentation folder for this task")

    gen_path = os.path.join(_BACKEND_ROOT, "generated-docs", site_slug)
    if os.path.isdir(gen_path):
        shutil.rmtree(gen_path, ignore_errors=True)

    db.delete(task)
    db.commit()

    remaining = (
        db.query(DocumentationTask)
        .filter(DocumentationTask.repository_id == repo_id)
        .count()
    )
    if remaining == 0:
        r = db.query(Repository).filter(Repository.id == repo_id).first()
        if r:
            _safe_remove_source(r.local_path or "")
            db.delete(r)
            db.commit()

    return {"status": "ok", "deleted_slug": site_slug}


@router.get("/stats")
async def get_stats(db: Session = Depends(get_db)):
    total_repos = db.query(Repository).count()
    avg_coverage = db.query(DocumentationTask).with_entities(DocumentationTask.coverage_percentage).all()
    
    avg = sum([c[0] for c in avg_coverage]) / len(avg_coverage) if avg_coverage else 0
    
    return {
        "total_repos": total_repos,
        "avg_coverage": round(avg, 2),
        "total_tasks": len(avg_coverage)
    }
