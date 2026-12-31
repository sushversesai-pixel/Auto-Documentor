"""API tests: validation, jobs, isolation, exports, demo restrictions, cleanup."""
import io
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.core.config import VERSION
from app.main import app
from app.models.db import Job, Project, SessionLocal
from app.services import projects as svc
from conftest import HEADERS, wait_for_job
from fastapi.testclient import TestClient

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def create_sample(client, sample="sample-python", settings=None):
    res = client.post("/api/v1/projects/sample", json={"sample": sample, "settings": settings or {}}, headers=HEADERS)
    assert res.status_code == 202, res.text
    data = res.json()
    return data["project_id"], data["job"]


def test_health_and_meta_endpoints(client):
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "version": VERSION, "mode": "local"}
    assert "no-store" in health.headers.get("cache-control", "")
    assert health.headers.get("x-content-type-options") == "nosniff"
    meta = client.get("/api/v1/meta").json()
    assert meta["product"] == "Auto Documenter"
    assert meta["version"] == VERSION
    assert {lang["language"] for lang in meta["supported_languages"]} >= {"Python", "JavaScript", "TypeScript", "Java"}
    assert meta["ai"]["enabled"] is False
    assert meta["limits"]["zip_upload"] is True
    assert "third parties" in meta["privacy"]
    samples = client.get("/api/v1/samples").json()
    assert {s["id"] for s in samples} == {"sample-python", "sample-javascript", "sample-java"}


def test_csrf_header_and_origin_checks(client):
    no_header = client.post("/api/v1/projects/sample", json={"sample": "sample-python"})
    assert no_header.status_code == 403
    bad_origin = client.post(
        "/api/v1/projects/sample", json={"sample": "sample-python"},
        headers={**HEADERS, "Origin": "https://evil.example"},
    )
    assert bad_origin.status_code == 403
    assert "Cross-origin" in bad_origin.json()["detail"]


def test_security_headers_on_frontend_response(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "default-src 'self'" in res.headers.get("content-security-policy", "")
    assert res.headers.get("x-frame-options") == "DENY"
    assert res.headers.get("referrer-policy") == "no-referrer"
    assert "autodoc_session" in res.cookies or "autodoc_session" in client.cookies


def test_sample_project_full_flow(client):
    pid, job = create_sample(client)
    job = wait_for_job(client, pid)
    assert job["status"] == "completed", job
    assert job["progress"] == 100 and job["step"] == "Completed"
    detail = client.get(f"/api/v1/projects/{pid}").json()
    assert detail["status"] == "completed"
    assert detail["stats"]["symbols"] == 24
    assert detail["stats"]["analyzed_files"] == 8
    assert detail["revision"] == "bundled-sample"
    assert detail["health"]["score"] is not None and 0 <= detail["health"]["score"] <= 100
    assert detail["build"]["status"] == "ok"
    assert detail["changes"]["full_regeneration"] is True

    docs = client.get(f"/api/v1/projects/{pid}/docs").json()
    assert docs["count"] >= 14
    assert any(p["path"] == "index.md" for p in docs["pages"])
    page = client.get(f"/api/v1/projects/{pid}/docs/index.md").json()
    assert page["generated"] is True and page["edited"] is False
    assert "Task Manager" in page["content"]

    arch = client.get(f"/api/v1/projects/{pid}/architecture").json()
    assert "module-dependencies" in arch["available"]
    diagram = client.get(f"/api/v1/projects/{pid}/diagrams/module-dependencies")
    assert diagram.status_code == 200 and "flowchart" in diagram.text
    assert "attachment" in diagram.headers["content-disposition"]
    assert client.get(f"/api/v1/projects/{pid}/diagrams/nope").status_code == 404
    health = client.get(f"/api/v1/projects/{pid}/health").json()
    assert health["score"] == detail["health"]["score"]


def test_exports(client):
    pid, _ = create_sample(client)
    assert wait_for_job(client, pid)["status"] == "completed"
    markdown = client.get(f"/api/v1/projects/{pid}/export/markdown")
    assert markdown.status_code == 200 and markdown.headers["content-type"] == "application/zip"
    assert "attachment; filename=" in markdown.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(markdown.content)) as zf:
        assert "index.md" in zf.namelist()
    mkdocs = client.get(f"/api/v1/projects/{pid}/export/mkdocs")
    assert mkdocs.status_code == 200 and b"site_name" in mkdocs.content
    health_json = client.get(f"/api/v1/projects/{pid}/export/health")
    assert b'"metrics"' in health_json.content
    health_md = client.get(f"/api/v1/projects/{pid}/export/health?format=md")
    assert b"# Documentation Health Report" in health_md.content
    diagrams = client.get(f"/api/v1/projects/{pid}/export/diagrams")
    with zipfile.ZipFile(io.BytesIO(diagrams.content)) as zf:
        assert all(n.startswith("diagrams/") and n.endswith(".mmd") for n in zf.namelist())
    site = client.get(f"/api/v1/projects/{pid}/export/site")
    assert site.status_code == 200
    with zipfile.ZipFile(io.BytesIO(site.content)) as zf:
        assert "site/index.html" in zf.namelist()
    everything = client.get(f"/api/v1/projects/{pid}/export/all")
    with zipfile.ZipFile(io.BytesIO(everything.content)) as zf:
        names = zf.namelist()
        assert "mkdocs.yml" in names and "documentation-health.json" in names and "docs/index.md" in names
    assert client.get(f"/api/v1/projects/{pid}/export/bogus").status_code == 400


def test_manual_edit_and_regeneration(client):
    pid, _ = create_sample(client)
    assert wait_for_job(client, pid)["status"] == "completed"
    edit = client.put(f"/api/v1/projects/{pid}/docs/index.md", json={"content": "# Hand-written overview\n"}, headers=HEADERS)
    assert edit.status_code == 200 and edit.json()["edited"] is True
    detail = client.get(f"/api/v1/projects/{pid}").json()
    assert detail["manifest_pages"]["index.md"]["edited"] is True
    assert detail["build"]["status"] == "stale"

    regen = client.post(f"/api/v1/projects/{pid}/regenerate", json={"overwrite": False}, headers=HEADERS)
    assert regen.status_code == 202
    job = wait_for_job(client, pid)
    assert job["status"] == "completed", job
    page = client.get(f"/api/v1/projects/{pid}/docs/index.md").json()
    assert page["content"] == "# Hand-written overview\n" and page["edited"] is True

    regen2 = client.post(f"/api/v1/projects/{pid}/regenerate", json={"overwrite": True}, headers=HEADERS)
    assert regen2.status_code == 202
    assert wait_for_job(client, pid)["status"] == "completed"
    page = client.get(f"/api/v1/projects/{pid}/docs/index.md").json()
    assert page["content"].startswith("# Task Manager (Python)") and page["edited"] is False

    # Site export rebuilds after a manual edit.
    client.put(f"/api/v1/projects/{pid}/docs/index.md", json={"content": "# Edited again\n"}, headers=HEADERS)
    site = client.get(f"/api/v1/projects/{pid}/export/site")
    assert site.status_code == 200
    with zipfile.ZipFile(io.BytesIO(site.content)) as zf:
        html = zf.read("site/index.html").decode("utf-8", errors="replace")
        assert "Edited again" in html


def test_invalid_page_paths_are_rejected(client):
    pid, _ = create_sample(client)
    assert wait_for_job(client, pid)["status"] == "completed"
    assert client.get(f"/api/v1/projects/{pid}/docs/../../etc/passwd").status_code in {400, 404}
    assert client.get(f"/api/v1/projects/{pid}/docs/%2e%2e%2f%2e%2e%2fetc%2fpasswd").status_code in {400, 404}
    assert client.put(f"/api/v1/projects/{pid}/docs/missing.md", json={"content": "x"}, headers=HEADERS).status_code == 404
    assert client.put(f"/api/v1/projects/{pid}/docs/index.txt", json={"content": "x"}, headers=HEADERS).status_code in {400, 404}


def test_invalid_github_imports_are_rejected(client):
    for url in ["http://github.com/a/b", "https://localhost/a/b", "https://github.com/a", "not-a-url", "https://gitlab.com/a/b"]:
        res = client.post("/api/v1/projects/github", json={"url": url}, headers=HEADERS)
        assert res.status_code == 400, url
    bad_ref = client.post("/api/v1/projects/github", json={"url": "https://github.com/owner/repo", "ref": "../evil"}, headers=HEADERS)
    assert bad_ref.status_code == 400
    bad_sample = client.post("/api/v1/projects/sample", json={"sample": "does-not-exist"}, headers=HEADERS)
    assert bad_sample.status_code == 400


def make_zip_bytes(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


def test_zip_upload_flow_and_unsafe_archive_rejection(client):
    entries = {
        "myapp/main.py": (EXAMPLES / "sample-python/app/config.py").read_bytes(),
        "myapp/requirements.txt": b"fastapi==0.111.0\n",
        "myapp/README.md": b"# My App\n\n## Installation\npip install -r requirements.txt\n",
    }
    res = client.post(
        "/api/v1/projects/zip",
        files={"file": ("myapp.zip", make_zip_bytes(entries), "application/zip")},
        data={"settings": "{}"},
        headers=HEADERS,
    )
    assert res.status_code == 202, res.text
    pid = res.json()["project_id"]
    job = wait_for_job(client, pid)
    assert job["status"] == "completed", job
    detail = client.get(f"/api/v1/projects/{pid}").json()
    assert detail["name"] == "myapp" and detail["source_type"] == "zip"
    assert detail["stats"]["analyzed_files"] == 1

    bad = client.post(
        "/api/v1/projects/zip",
        files={"file": ("evil.zip", make_zip_bytes({"../escape.txt": b"x", "ok.py": b"pass"}), "application/zip")},
        data={"settings": "{}"},
        headers=HEADERS,
    )
    assert bad.status_code == 202
    bad_pid = bad.json()["project_id"]
    bad_job = wait_for_job(client, bad_pid)
    assert bad_job["status"] == "failed"
    assert "path traversal" in bad_job["error"].lower()
    bad_detail = client.get(f"/api/v1/projects/{bad_pid}").json()
    assert bad_detail["status"] == "failed"

    not_zip = client.post(
        "/api/v1/projects/zip",
        files={"file": ("notes.txt", b"hello", "text/plain")},
        data={"settings": "{}"}, headers=HEADERS,
    )
    assert not_zip.status_code == 400
    invalid_settings = client.post(
        "/api/v1/projects/zip",
        files={"file": ("a.zip", make_zip_bytes({"a.py": b"x"}), "application/zip")},
        data={"settings": "not-json"}, headers=HEADERS,
    )
    assert invalid_settings.status_code == 400


def test_demo_mode_restricts_zip_and_ai(client, monkeypatch):
    monkeypatch.setenv("AUTODOC_MODE", "demo")
    try:
        meta = client.get("/api/v1/meta").json()
        assert meta["mode"] == "demo" and meta["limits"]["zip_upload"] is False
        res = client.post(
            "/api/v1/projects/zip",
            files={"file": ("a.zip", make_zip_bytes({"a.py": b"x"}), "application/zip")},
            data={"settings": "{}"}, headers=HEADERS,
        )
        assert res.status_code == 403
        assert "disabled in public demo mode" in res.json()["detail"]
        monkeypatch.setenv("AUTODOC_AI_ENABLED", "true")
        assert client.get("/api/v1/meta").json()["ai"]["enabled"] is False
    finally:
        monkeypatch.setenv("AUTODOC_MODE", "local")


def test_project_isolation_between_sessions(client):
    pid, _ = create_sample(client)
    assert wait_for_job(client, pid)["status"] == "completed"
    with TestClient(app) as other:
        assert other.get(f"/api/v1/projects/{pid}").status_code == 404
        assert other.get(f"/api/v1/projects/{pid}/docs").status_code == 404
        assert other.get(f"/api/v1/projects/{pid}/docs/index.md").status_code == 404
        assert other.get(f"/api/v1/projects/{pid}/health").status_code == 404
        assert other.get(f"/api/v1/projects/{pid}/export/all").status_code == 404
        assert other.get(f"/api/v1/projects/{pid}/architecture").status_code == 404
        assert other.put(f"/api/v1/projects/{pid}/docs/index.md", json={"content": "hack"}, headers=HEADERS).status_code == 404
        assert other.post(f"/api/v1/projects/{pid}/regenerate", json={"overwrite": True}, headers=HEADERS).status_code == 404
        assert other.delete(f"/api/v1/projects/{pid}", headers=HEADERS).status_code == 404
        assert all(p["id"] != pid for p in other.get("/api/v1/projects").json())
    # The owner still sees the project unchanged.
    assert client.get(f"/api/v1/projects/{pid}").status_code == 200


def test_delete_project_removes_files(client):
    pid, _ = create_sample(client)
    assert wait_for_job(client, pid)["status"] == "completed"
    assert svc.project_root(pid).is_dir()
    res = client.delete(f"/api/v1/projects/{pid}", headers=HEADERS)
    assert res.status_code == 200 and res.json()["deleted"] == pid
    assert client.get(f"/api/v1/projects/{pid}").status_code == 404
    assert not svc.project_root(pid).exists()


def test_interrupted_jobs_are_marked_failed():
    db = SessionLocal()
    try:
        project = Project(id="interrupted-test", session_id="s", name="p", source_type="sample", status="analyzing")
        job = Job(id="job-interrupted", project_id=project.id, kind="process", status="running", progress=40, step="Analyzing")
        db.add(project)
        db.add(job)
        db.commit()
    finally:
        db.close()
    assert svc.recover_interrupted_jobs() >= 1
    db = SessionLocal()
    try:
        job = db.get(Job, "job-interrupted")
        project = db.get(Project, "interrupted-test")
        assert job.status == "failed" and "interrupted" in job.error.lower()
        assert job.progress == 40  # not falsely reported as complete
        assert project.status == "failed" and project.error
        db.delete(job)
        db.delete(project)
        db.commit()
    finally:
        db.close()


def test_expired_projects_are_cleaned_up(monkeypatch):
    pid = "expired-test-project"
    root = svc.project_root(pid)
    root.mkdir(parents=True, exist_ok=True)
    (root / "source").mkdir(exist_ok=True)
    (root / "source" / "a.py").write_text("x = 1\n", encoding="utf-8")
    db = SessionLocal()
    try:
        project = Project(id=pid, session_id="s", name="expired", source_type="zip", status="completed")
        project.updated_at = datetime.now(timezone.utc) - timedelta(days=30)
        db.add(project)
        db.commit()
    finally:
        db.close()
    svc.cleanup_expired()
    assert not root.exists()
    db = SessionLocal()
    try:
        assert db.get(Project, pid) is None
    finally:
        db.close()


def test_unknown_project_and_api_route_404(client):
    assert client.get("/api/v1/projects/does-not-exist").status_code == 404
    assert client.get("/api/v1/does-not-exist").status_code == 404
    assert client.get("/api/v1/projects/does-not-exist/job").status_code == 404


def test_job_limit_enforced(monkeypatch):
    # Make the scheduling slow so jobs stay pending while the limit is checked.
    calls = []

    def slow_submit(fn, arg):
        calls.append(arg)

        class Dummy:
            def add_done_callback(self, _cb):
                return None

        return Dummy()

    monkeypatch.setattr(svc, "executor", lambda: type("E", (), {"submit": staticmethod(slow_submit)})())
    with TestClient(app) as c:
        headers = HEADERS
        res1 = c.post("/api/v1/projects/sample", json={"sample": "sample-python"}, headers=headers)
        assert res1.status_code == 202
        res2 = c.post("/api/v1/projects/sample", json={"sample": "sample-python"}, headers=headers)
        assert res2.status_code == 202
        res3 = c.post("/api/v1/projects/sample", json={"sample": "sample-python"}, headers=headers)
        assert res3.status_code == 429
        assert "already running" in res3.json()["detail"]
        # Clean up rows created by this test.
        db = SessionLocal()
        try:
            ids = [res1.json()["project_id"], res2.json()["project_id"]]
            for pid in ids:
                for job in db.query(Job).filter(Job.project_id == pid).all():
                    db.delete(job)
                proj = db.get(Project, pid)
                if proj:
                    db.delete(proj)
                svc.delete_project_files(pid)
            db.commit()
        finally:
            db.close()
    time.sleep(0.05)
