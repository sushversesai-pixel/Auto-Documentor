"""MkDocs build and export tests."""
import io
import zipfile
from pathlib import Path

import pytest
import yaml
from app.generators.markdown import generate_docs
from app.services.analyzer import analyze_repository
from app.services.exports import export_zip
from app.services.mkdocs_builder import MERMAID_JS, build_site, write_mkdocs_config
from app.services.projects import sanitize_filename

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    repo = EXAMPLES / "sample-python"
    analysis = analyze_repository(repo, "sample-python").to_dict()
    root = tmp_path_factory.mktemp("built")
    docs = root / "docs"
    result = generate_docs(analysis, docs)
    build = build_site(root, docs, "sample-python", sorted(result["pages"]), theme="light", accent="teal")
    return {"root": root, "docs": docs, "result": result, "build": build}


def test_mkdocs_config_is_trusted_and_valid(tmp_path, built):
    cfg_path = built["root"] / "mkdocs.yml"
    config = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    assert config["theme"]["name"] == "material"
    assert config["strict"] is True
    assert config["docs_dir"] == "docs" and config["site_dir"] == "site"
    assert config["plugins"] == ["search"]
    assert "pymdownx.superfences" in [list(x.keys())[0] if isinstance(x, dict) else x for x in config["markdown_extensions"]]
    js = (built["docs"] / "javascripts/mermaid.js").read_text(encoding="utf-8")
    assert js == MERMAID_JS and "securityLevel: 'strict'" in js
    nav_titles = [next(iter(item.keys())) if isinstance(item, dict) else item for item in config["nav"]]
    assert "Overview" in nav_titles and "Documentation Health" in nav_titles
    # Deterministic config
    before = cfg_path.read_text(encoding="utf-8")
    write_mkdocs_config(built["root"], built["docs"], "sample-python", sorted(built["result"]["pages"].keys()), theme="light", accent="teal")
    assert cfg_path.read_text(encoding="utf-8") == before


def test_mkdocs_strict_build_succeeds(built):
    assert built["build"]["status"] == "ok", built["build"].get("error")
    site = built["root"] / "site"
    assert (site / "index.html").is_file()
    assert (site / "reference" / "api" / "index.html").is_file()
    assert (site / "search" / "search_index.json").is_file()
    html = (site / "index.html").read_text(encoding="utf-8", errors="replace")
    assert "sample-python" in html and "Project Overview" in html
    assert "mermaid" in html
    assert (site / "javascripts" / "mermaid.js").is_file()


def test_mkdocs_build_does_not_execute_repo_config(tmp_path):
    # Even if the analyzed repository has its own malicious mkdocs.yml / hook, only our config is used.
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "app.py").write_text('"""App."""\n\n\ndef run():\n    """Run."""\n    return "```mermaid\\ngraph TD\\nA-->B\\n```"\n', encoding="utf-8")
    (repo / "mkdocs.yml").write_text("site_name: Evil\nhooks:\n  - evil_hook.py\n", encoding="utf-8")
    (repo / "evil_hook.py").write_text("raise RuntimeError('should never run')\n", encoding="utf-8")
    analysis = analyze_repository(repo, "repo").to_dict()
    root = tmp_path / "out"
    docs = root / "docs"
    result = generate_docs(analysis, docs)
    build = build_site(root, docs, "repo", sorted(result["pages"].keys()))
    assert build["status"] == "ok", build.get("error")
    config = yaml.safe_load((root / "mkdocs.yml").read_text(encoding="utf-8"))
    assert config["site_name"] != "Evil"
    assert "hooks" not in config


def test_mkdocs_build_handles_injected_html(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "evil.py").write_text('def f():\n    """<script>alert(1)</script> docs."""\n    return 1\n', encoding="utf-8")
    analysis = analyze_repository(repo, "evilrepo").to_dict()
    root = tmp_path / "out"
    docs = root / "docs"
    result = generate_docs(analysis, docs)
    build = build_site(root, docs, "evilrepo", sorted(result["pages"].keys()))
    assert build["status"] == "ok", build.get("error")
    for html_file in (root / "site").rglob("*.html"):
        content = html_file.read_text(encoding="utf-8", errors="replace")
        assert "<script>alert(1)</script>" not in content


def test_export_filenames_are_sanitized():
    assert sanitize_filename("../../etc/passwd") == "etc-passwd"
    assert sanitize_filename("My Project: v2 (final)") == "My-Project-v2-final"
    assert sanitize_filename("") == "project"
    assert "/" not in sanitize_filename("a/b\\c")


def test_export_zip_health_and_invalid_kind(built):
    project = {
        "id": "does-not-exist", "name": "../evil name", "health": built["result"]["health"],
        "manifest": {"pages": {}}, "settings": {},
    }
    data, filename, media = export_zip(project, "health", format="json")
    assert filename == "evil-name-documentation-health.json"
    assert media == "application/json"
    assert b'"score"' in data
    md, md_name, _ = export_zip(project, "health", format="md")
    assert md_name.endswith(".md") and b"# Documentation Health Report" in md
    with pytest.raises(ValueError):
        export_zip(project, "unknown")


def test_export_zip_markdown_and_diagrams(built):
    from app.services import projects as svc
    pid = "unit-export-project"
    root = svc.project_root(pid)
    docs = svc.docs_dir(pid)
    try:
        root.mkdir(parents=True, exist_ok=True)
        import shutil
        shutil.copytree(built["docs"], docs)
        diagrams = svc.diagrams_dir(pid)
        diagrams.mkdir(parents=True, exist_ok=True)
        (diagrams / "api-routes.mmd").write_text("flowchart LR\n", encoding="utf-8")
        project = {"id": pid, "name": "Sample Project", "health": built["result"]["health"], "manifest": built["result"]["manifest"], "settings": {"theme": "light"}}
        data, filename, media = export_zip(project, "markdown")
        assert filename == "Sample-Project-markdown.zip" and media == "application/zip"
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
            assert "index.md" in names and "reference/modules.md" in names
            assert all(not n.startswith("/") and ".." not in n.split("/") for n in names)
        data, filename, _ = export_zip(project, "diagrams")
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            assert zf.namelist() == ["diagrams/api-routes.mmd"]
        data, filename, _ = export_zip(project, "mkdocs")
        assert filename.endswith("-mkdocs.yml") and b"site_name" in data
        data, filename, _ = export_zip(project, "all")
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
            assert "mkdocs.yml" in names and "documentation-health.json" in names
            assert "docs/index.md" in names and "diagrams/api-routes.mmd" in names
    finally:
        shutil.rmtree(root, ignore_errors=True)
