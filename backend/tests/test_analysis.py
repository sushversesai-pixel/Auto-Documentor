"""Static analysis engine tests against controlled fixtures."""
from pathlib import Path

import pytest
from app.core.config import Limits
from app.services.analyzer import analyze_repository

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


@pytest.fixture(scope="module")
def py_analysis():
    return analyze_repository(EXAMPLES / "sample-python", "sample-python").to_dict()


@pytest.fixture(scope="module")
def js_analysis():
    return analyze_repository(EXAMPLES / "sample-javascript", "sample-javascript").to_dict()


@pytest.fixture(scope="module")
def java_analysis():
    return analyze_repository(EXAMPLES / "sample-java", "sample-java").to_dict()


def names(analysis, kind=None):
    return {s["qualname"] for s in analysis["symbols"] if kind is None or s["kind"] == kind}


class TestPythonAnalysis:
    def test_expected_symbols(self, py_analysis):
        assert py_analysis["languages"] == {"Python": 8}
        expected_classes = {"Task", "TaskService", "MemoryRepository"}
        expected_functions = {"load_settings", "format_due_date", "parse_priority", "list_tasks", "create_task", "get_task", "delete_task"}
        assert expected_classes <= names(py_analysis, "class")
        assert expected_functions <= names(py_analysis, "function")
        assert {"TaskService.create_task", "TaskService.delete_task", "MemoryRepository.add"} <= names(py_analysis, "method")

    def test_params_returns_and_docstrings(self, py_analysis):
        syms = {s["qualname"]: s for s in py_analysis["symbols"]}
        create = syms["TaskService.create_task"]
        assert [p["name"] for p in create["params"]] == ["title", "priority"]
        assert "Create and store a new task" in create["doc"]
        assert create["is_public"] is True
        assert syms["TaskService.delete_task"]["doc"] == ""
        assert syms["TaskService.delete_task"]["is_public"] is True
        assert syms["_internal_helper"]["is_public"] is False
        assert syms["Task"]["bases"] == []
        assert syms["MemoryRepository.__init__"]["is_public"] is False
        assert [p["name"] for p in syms["TaskService.get_task"]["params"]] == ["title"]

    def test_routes(self, py_analysis):
        routes = {(r["method"], r["path"]) for r in py_analysis["routes"]}
        assert routes == {("GET", "/tasks"), ("POST", "/tasks"), ("GET", "/tasks/{task_id}"), ("DELETE", "/tasks/{task_id}")}
        assert all(r["framework"] == "fastapi" for r in py_analysis["routes"])
        assert all(r["file"] == "app/main.py" for r in py_analysis["routes"])

    def test_dependencies_config_internal_imports(self, py_analysis):
        deps = {(d["name"], d["version"], d["manager"]) for d in py_analysis["dependencies"]}
        assert ("fastapi", "==0.111.0", "pip") in deps
        assert len(deps) == 3
        cfg = {c["name"] for c in py_analysis["config_vars"]}
        assert {"TASKS_DB_PATH", "TASKS_DEBUG", "TASKS_MAX_ITEMS"} <= cfg
        # "from app.config import ..." is an internal import
        main_mod = next(m for m in py_analysis["modules"] if m["path"] == "app/main.py")
        assert "app.config" in main_mod["imports"]
        assert any(ep["type"] == "main_block" and ep["file"] == "app/main.py" for ep in py_analysis["entry_points"])
        assert "tests/test_tasks.py" in py_analysis["test_files"]


class TestJavaScriptAnalysis:
    def test_symbols_routes_dependencies(self, js_analysis):
        assert js_analysis["languages"] == {"JavaScript": 4}
        assert {"Inventory", "formatItem", "clampQuantity", "legacyFormatter", "startServer"} <= names(js_analysis)
        syms = {s["qualname"]: s for s in js_analysis["symbols"]}
        assert "Inventory.add" in syms
        assert [p["name"] for p in syms["Inventory.add"]["params"]] == ["sku", "quantity"]
        assert "Add or update an item" in syms["Inventory.add"]["doc"]
        assert "sku" in syms["Inventory.add"]["doc"] and "quantity" in syms["Inventory.add"]["doc"]
        assert syms["Inventory"]["bases"] == []
        assert [p["name"] for p in syms["clampQuantity"]["params"]] == ["value"]
        assert "@returns" in syms["clampQuantity"]["doc"]
        assert "@param sku" in syms["Inventory.add"]["doc"]
        assert "Format an inventory item" in syms["formatItem"]["doc"]
        routes = {(r["method"], r["path"]) for r in js_analysis["routes"]}
        assert routes == {("GET", "/items"), ("POST", "/items"), ("GET", "/items/:sku"), ("DELETE", "/items/:sku")}
        assert all(r["framework"] == "express" for r in js_analysis["routes"])
        deps = {(d["name"], d["manager"], d["scope"]) for d in js_analysis["dependencies"]}
        assert ("express", "npm", "runtime") in deps and ("jest", "npm", "dev") in deps
        cfg = {c["name"] for c in js_analysis["config_vars"]}
        assert {"PORT", "INVENTORY_NAME"} <= cfg
        assert any(ep["type"] == "package_main" for ep in js_analysis["entry_points"])


class TestJavaAnalysis:
    def test_symbols_routes_dependencies(self, java_analysis):
        assert java_analysis["languages"] == {"Java": 5}
        assert {"OrderService", "OrderController", "BaseService", "Order"} <= names(java_analysis, "class")
        syms = {s["qualname"]: s for s in java_analysis["symbols"]}
        assert syms["OrderService"]["bases"] == ["BaseService"]
        assert "Stores and queries customer orders" in syms["OrderService"]["doc"]
        assert [p["name"] for p in syms["OrderService.addOrder"]["params"]] == ["order"]
        assert "order to add" in syms["OrderService.addOrder"]["doc"]
        assert syms["OrderService.findOrder"]["returns"] == "Optional<Order>"
        assert syms["OrderService.clear"]["is_public"] is False
        routes = {(r["method"], r["path"]) for r in java_analysis["routes"]}
        assert routes == {("GET", "/orders"), ("POST", "/orders"), ("GET", "/orders/{id}")}
        assert all(r["framework"] == "spring" for r in java_analysis["routes"])
        deps = {(d["name"], d["manager"], d["scope"]) for d in java_analysis["dependencies"]}
        assert ("org.springframework.boot:spring-boot-starter-web", "maven", "runtime") in deps
        assert ("org.junit.jupiter:junit-jupiter", "maven", "test") in deps


class TestRobustness:
    def test_malformed_and_unsupported_files_do_not_fail_repository(self, tmp_path):
        (tmp_path / "broken.py").write_text("def broken(:\n    pass\n", encoding="utf-8")
        (tmp_path / "good.py").write_text('"""Good module."""\n\n\ndef ok():\n    """Works."""\n    return 1\n', encoding="utf-8")
        (tmp_path / "notes.go").write_text("package main\nfunc main() {}\n", encoding="utf-8")
        result = analyze_repository(tmp_path, "mixed").to_dict()
        by_path = {f["path"]: f for f in result["files"]}
        assert by_path["broken.py"]["parse_status"] == "error"
        assert by_path["good.py"]["parse_status"] == "ok"
        assert by_path["notes.go"]["analyzed"] is False and by_path["notes.go"]["language"] == "Go"
        assert "ok" in names(result)
        assert any("broken.py" in w for w in result["warnings"])
        assert result["languages"] == {"Python": 2}

    def test_secret_files_excluded_and_secrets_redacted(self, tmp_path):
        (tmp_path / "app.py").write_text(
            '"""Module docs."""\n\n\ndef use_key():\n    """Uses key ghp_abcdefghijklmnopqrstuvwxyz0123456789 for login."""\n    return 1\n',
            encoding="utf-8",
        )
        (tmp_path / ".env").write_text("SECRET=abc\n", encoding="utf-8")
        (tmp_path / "server.pem").write_text("-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----\n", encoding="utf-8")
        (tmp_path / "node_modules").mkdir()
        (tmp_path / "node_modules" / "lib.js").write_text("function nope() {}\n", encoding="utf-8")
        (tmp_path / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00")
        result = analyze_repository(tmp_path, "sec").to_dict()
        paths = {f["path"] for f in result["files"]}
        assert paths == {"app.py"}
        assert result["excluded"].get("sensitive_file", 0) >= 2
        assert result["redacted_files"] == 1
        doc = result["symbols"][0]["doc"]
        assert "ghp_" not in doc and "[REDACTED]" in doc

    def test_symlinks_are_not_followed(self, tmp_path):
        outside = tmp_path.parent / "outside-secret.txt"
        outside.write_text("secret", encoding="utf-8")
        repo = tmp_path / "repo"
        repo.mkdir()
        (repo / "ok.py").write_text("def ok():\n    pass\n", encoding="utf-8")
        try:
            (repo / "link.py").symlink_to(outside)
        except (OSError, NotImplementedError):
            pytest.skip("Symlinks not available on this system")
        result = analyze_repository(repo, "links").to_dict()
        assert {f["path"] for f in result["files"]} == {"ok.py"}
        assert result["excluded"].get("symlink", 0) >= 1

    def test_analysis_limits_and_extra_excludes(self, tmp_path):
        for i in range(10):
            (tmp_path / f"m{i}.py").write_text(f"def f{i}():\n    pass\n", encoding="utf-8")
        (tmp_path / "skipme").mkdir()
        (tmp_path / "skipme" / "x.py").write_text("def skipped():\n    pass\n", encoding="utf-8")
        result = analyze_repository(tmp_path, "limited", extra_excludes={"skipme"}, lim=Limits(max_files=5)).to_dict()
        assert len(result["files"]) == 5
        assert "skipme" not in {f["path"].split("/")[0] for f in result["files"]}
        assert any("File limit" in w for w in result["warnings"])
        assert "skipped" not in names(result)

    def test_flask_route_and_relative_imports(self, tmp_path):
        (tmp_path / "pkg").mkdir()
        (tmp_path / "pkg" / "__init__.py").write_text("", encoding="utf-8")
        (tmp_path / "pkg" / "views.py").write_text(
            "from flask import Flask\nfrom . import helpers\napp = Flask(__name__)\n\n@app.route('/health', methods=['GET', 'POST'])\ndef health():\n    return 'ok'\n",
            encoding="utf-8",
        )
        (tmp_path / "pkg" / "helpers.py").write_text("def helper():\n    pass\n", encoding="utf-8")
        result = analyze_repository(tmp_path, "flask").to_dict()
        route = result["routes"][0]
        assert route["framework"] == "flask"
        assert route["path"] == "/health" and route["method"] == "GET,POST"

    def test_dependency_manifests(self, tmp_path):
        (tmp_path / "pyproject.toml").write_text(
            '[project]\nname = "x"\ndependencies = ["requests>=2.0", "rich"]\n[project.optional-dependencies]\ndev = ["pytest"]\n',
            encoding="utf-8",
        )
        (tmp_path / "build.gradle").write_text(
            "dependencies {\n  implementation 'org.slf4j:slf4j-api:2.0.9'\n  testImplementation 'junit:junit:4.13'\n}\n",
            encoding="utf-8",
        )
        result = analyze_repository(tmp_path, "manifests").to_dict()
        deps = {(d["name"], d["manager"], d["scope"]) for d in result["dependencies"]}
        assert ("requests", "pip", "runtime") in deps
        assert ("pytest", "pip", "optional:dev") in deps
        assert ("org.slf4j:slf4j-api", "gradle", "runtime") in deps
        assert ("junit:junit", "gradle", "dev") in deps
