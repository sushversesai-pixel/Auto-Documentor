"""Documentation generation, incremental regeneration and Mermaid tests."""
import shutil
from pathlib import Path

import pytest
from app.generators.markdown import generate_docs, module_page_path
from app.generators.mermaid import (
    build_all_diagrams,
    class_inheritance_diagram,
    module_dependency_diagram,
    route_map_diagram,
    safe_label,
)
from app.services.analyzer import analyze_repository

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


@pytest.fixture(scope="module")
def python_analysis():
    return analyze_repository(EXAMPLES / "sample-python", "sample-python").to_dict()


@pytest.fixture(scope="module")
def js_analysis():
    return analyze_repository(EXAMPLES / "sample-javascript", "sample-javascript").to_dict()


@pytest.fixture(scope="module")
def java_analysis():
    return analyze_repository(EXAMPLES / "sample-java", "sample-java").to_dict()


def test_generates_all_expected_pages(python_analysis, tmp_path):
    result = generate_docs(python_analysis, tmp_path / "docs")
    pages = result["pages"]
    for name in [
        "index.md", "getting-started.md", "project-structure.md", "architecture.md",
        "reference/modules.md", "reference/classes.md", "reference/functions.md", "reference/api.md",
        "dependencies.md", "configuration.md", "usage-examples.md", "testing.md",
        "documentation-health.md", "limitations.md",
    ]:
        assert name in pages, name
    assert module_page_path("app/services/tasks.py") in pages
    assert (tmp_path / "docs/index.md").is_file()
    assert (tmp_path / "docs/manifest.json").is_file()
    index = pages["index.md"]
    assert "24 symbols" in index and "4 API routes" in index
    assert "Documentation health" in index
    # Source references with line numbers
    assert "app/services/tasks.py:" in pages[module_page_path("app/services/tasks.py")]
    # Getting started uses manifest-detected commands
    assert "pip install -r requirements.txt" in pages["getting-started.md"]
    # Dependencies table
    assert "fastapi" in pages["dependencies.md"] and "==0.111.0" in pages["dependencies.md"]
    assert "TASKS_DB_PATH" in pages["configuration.md"]
    # Generated summaries and source-authored docs are distinguished
    tasks_page = pages[module_page_path("app/services/tasks.py")]
    assert "Source-authored documentation:" in tasks_page
    assert "No source-authored documentation" in tasks_page


def test_generation_is_deterministic(python_analysis, tmp_path):
    first = generate_docs(python_analysis, tmp_path / "a")
    second = generate_docs(python_analysis, tmp_path / "b")
    assert first["pages"] == second["pages"]
    assert first["diagrams"] == second["diagrams"]
    rerun = generate_docs(python_analysis, tmp_path / "a", previous_manifest=first["manifest"])
    assert rerun["written_pages"] == []
    assert rerun["preserved_pages"] == []


def test_unavailable_information_is_marked_not_invented(tmp_path):
    (tmp_path / "repo").mkdir()
    (tmp_path / "repo" / "mod.py").write_text("def plain():\n    pass\n", encoding="utf-8")
    analysis = analyze_repository(tmp_path / "repo", "bare").to_dict()
    result = generate_docs(analysis, tmp_path / "docs")
    pages = result["pages"]
    assert "Installation instructions are not available" in pages["getting-started.md"]
    assert "Usage examples are not available" in pages["usage-examples.md"]
    assert "No dependency manifests were found" in pages["dependencies.md"]
    assert "No test files were detected" in pages["testing.md"]
    assert "reference/api.md" not in pages
    assert "pip install" not in pages["getting-started.md"]
    assert "No environment variable reads" in pages["configuration.md"]


def test_manual_edits_are_preserved_unless_overwrite(python_analysis, tmp_path):
    docs = tmp_path / "docs"
    first = generate_docs(python_analysis, docs)
    manifest = first["manifest"]
    (docs / "index.md").write_text("# My manual overview\n", encoding="utf-8")
    manifest["pages"]["index.md"]["edited"] = True
    manifest["pages"]["index.md"]["generated"] = False
    second = generate_docs(python_analysis, docs, previous_manifest=manifest)
    assert "index.md" in second["preserved_pages"]
    assert (docs / "index.md").read_text(encoding="utf-8") == "# My manual overview\n"
    assert second["manifest"]["pages"]["index.md"]["edited"] is True
    third = generate_docs(python_analysis, docs, previous_manifest=second["manifest"], overwrite=True)
    assert "index.md" not in third["preserved_pages"]
    assert (docs / "index.md").read_text(encoding="utf-8").startswith("# sample-python")


def test_incremental_regeneration_added_modified_deleted(tmp_path):
    repo = tmp_path / "repo"
    shutil.copytree(EXAMPLES / "sample-python", repo)
    docs = tmp_path / "docs"
    first = generate_docs(analyze_repository(repo, "proj").to_dict(), docs)
    manifest = first["manifest"]
    tasks_page = module_page_path("app/services/tasks.py")

    # Modify a source file: add a public function.
    tasks_file = repo / "app/services/tasks.py"
    tasks_file.write_text(tasks_file.read_text(encoding="utf-8") + "\n\ndef archive_task(title):\n    \"\"\"Archive a task.\"\"\"\n    return title\n", encoding="utf-8")
    analysis2 = analyze_repository(repo, "proj").to_dict()
    second = generate_docs(analysis2, docs, previous_manifest=manifest)
    assert second["changes"]["modified"] == ["app/services/tasks.py"]
    assert second["changes"]["added"] == [] and second["changes"]["deleted"] == []
    assert tasks_page in second["affected_pages"]
    assert "archive_task" in second["pages"][tasks_page]
    assert any("added function archive_task" in s for s in second["changes"]["changed_symbols"])
    assert second["changes"]["full_regeneration"] is False
    assert "1 modified" in second["changes"]["summary"]
    assert "1 symbol change" in second["changes"]["summary"]
    assert "24 symbols" in first["pages"]["index.md"] and "25 symbols" in second["pages"]["index.md"]
    assert tasks_page in second["written_pages"]
    # Unaffected wildcard pages without content change were not written.
    assert module_page_path("app/config.py") not in second["written_pages"]

    # Add a file and delete a file.
    (repo / "app/extra.py").write_text('"""Extra module."""\n\n\ndef extra():\n    """Extra function."""\n', encoding="utf-8")
    (repo / "app/services/tasks.py").unlink()
    analysis3 = analyze_repository(repo, "proj").to_dict()
    third = generate_docs(analysis3, docs, previous_manifest=second["manifest"])
    assert "app/extra.py" in third["changes"]["added"]
    assert "app/services/tasks.py" in third["changes"]["deleted"]
    assert module_page_path("app/extra.py") in third["pages"]
    assert tasks_page in third["removed_pages"]
    assert not (docs / tasks_page).exists()
    assert module_page_path("app/services/tasks.py") not in third["manifest"]["pages"]

    # Dependency change triggers full regeneration.
    reqs = repo / "requirements.txt"
    reqs.write_text(reqs.read_text(encoding="utf-8") + "requests==2.32.3\n", encoding="utf-8")
    analysis4 = analyze_repository(repo, "proj").to_dict()
    fourth = generate_docs(analysis4, docs, previous_manifest=third["manifest"])
    assert fourth["changes"]["dependencies_changed"] is True
    assert fourth["changes"]["full_regeneration"] is True
    assert set(fourth["affected_pages"]) == set(fourth["pages"].keys())


def test_incremental_preserves_manual_edit_while_changing_other_pages(tmp_path):
    repo = tmp_path / "repo"
    shutil.copytree(EXAMPLES / "sample-python", repo)
    docs = tmp_path / "docs"
    first = generate_docs(analyze_repository(repo, "proj").to_dict(), docs)
    manifest = first["manifest"]
    (docs / "index.md").write_text("# Hand-written\n", encoding="utf-8")
    manifest["pages"]["index.md"].update({"edited": True, "generated": False})
    (repo / "app/config.py").write_text((repo / "app/config.py").read_text(encoding="utf-8") + "\n\nEXTRA = 1\n", encoding="utf-8")
    second = generate_docs(analyze_repository(repo, "proj").to_dict(), docs, previous_manifest=manifest)
    assert "index.md" in second["preserved_pages"]
    assert (docs / "index.md").read_text(encoding="utf-8") == "# Hand-written\n"


def test_static_html_and_mermaid_injection_is_escaped(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "evil.py").write_text(
        '"""Module with <script>alert(1)</script> and ``` fence."""\n\n\n'
        'def danger():\n    """<img src=x onerror=alert(1)> bad doc."""\n    return 1\n',
        encoding="utf-8",
    )
    analysis = analyze_repository(repo, "evil").to_dict()
    result = generate_docs(analysis, tmp_path / "docs")
    page = result["pages"][module_page_path("evil.py")]
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page
    assert "<img" not in page
    index = result["pages"]["index.md"]
    assert "<script>" not in index


def test_mermaid_label_sanitisation():
    assert '"' not in safe_label('evil"] --> x\nclick m1')
    assert "\n" not in safe_label("a\nb")
    assert safe_label("x" * 200).endswith("...")
    assert len(safe_label("x" * 200)) == 48
    assert "|" not in safe_label("a | b")
    assert "<" not in safe_label("<script>")


def test_mermaid_diagrams_from_analysis(python_analysis, js_analysis, java_analysis):
    py_diagrams = build_all_diagrams(python_analysis)
    assert "module-dependencies" in py_diagrams
    assert "architecture-overview" in py_diagrams
    assert "api-routes" in py_diagrams
    assert "app/main.py" in py_diagrams["module-dependencies"]
    assert 'm0["' in py_diagrams["module-dependencies"]
    assert "GET /tasks" in py_diagrams["api-routes"]

    java_diagrams = build_all_diagrams(java_analysis)
    assert "class-inheritance" in java_diagrams
    assert "BaseService" in java_diagrams["class-inheritance"]
    assert "-->" in java_diagrams["class-inheritance"]

    # JS has no inheritance and no cross-package edges.
    assert class_inheritance_diagram(js_analysis) is None
    assert "api-routes" in build_all_diagrams(js_analysis)


def test_mermaid_groups_large_graphs():
    modules = [{"path": f"pkg{i // 10}/mod{i}.py", "module": f"pkg{i // 10}.mod{i}", "imports": [f"pkg{(i + 1) // 10}.mod{i + 1}"], "symbols": [], "routes": []} for i in range(60)]
    analysis = {"modules": modules, "symbols": [], "routes": [], "dependencies": []}
    diagram = module_dependency_diagram(analysis, max_nodes=10)
    assert diagram is not None
    assert "Grouped" in diagram
    assert len(diagram.splitlines()) < 40
    routes = {"routes": [{"method": "GET", "path": f"/r{i}", "handler": f"h{i}", "file": "a.py", "line": i, "framework": "fastapi"} for i in range(40)], "modules": [], "symbols": [], "dependencies": []}
    route_diagram = route_map_diagram(routes, max_nodes=5)
    assert "more routes omitted" in route_diagram


def test_mermaid_injected_repository_names_are_safe(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / 'weird_name.py').write_text('def f():\n    pass\n', encoding="utf-8")
    analysis = analyze_repository(repo, 'evil"]\nclick').to_dict()
    diagram = module_dependency_diagram(analysis)
    assert diagram is not None
    for line in diagram.splitlines():
        assert not line.strip().startswith("click")
    pages = generate_docs(analysis, tmp_path / "docs")["pages"]
    assert 'evil"]' not in pages["index.md"]
    assert "```mermaid" in pages["architecture.md"]
