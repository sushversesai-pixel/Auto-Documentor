"""Real-world evaluation script.

Runs analysis, generation, MkDocs strict build and health scoring on:
- The three bundled sample projects (controlled fixtures)
- Auto Documenter's own repository
- Optionally an external public GitHub repository (cloned safely)

Writes docs/evaluation_results.json with measured values only.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from app.generators.markdown import generate_docs  # noqa: E402
from app.services.analyzer import analyze_repository  # noqa: E402
from app.services.ingest import clone_github  # noqa: E402
from app.services.mkdocs_builder import build_site  # noqa: E402


def evaluate(name: str, path: Path, source_type: str, expected: dict | None = None) -> dict:
    tracemalloc.start()
    started = time.perf_counter()
    analysis = analyze_repository(path, name)
    analysis_dict = analysis.to_dict()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        docs = root / "docs"
        result = generate_docs(analysis_dict, docs, max_diagram_nodes=25)
        build = build_site(root, docs, name, sorted(result["pages"].keys()))
    elapsed = time.perf_counter() - started
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    stats = analysis_dict["stats"]
    record = {
        "name": name,
        "source_type": source_type,
        "files_discovered": stats["total_files"],
        "files_analyzed": stats["analyzed_files"],
        "languages": analysis_dict["languages"],
        "symbols_extracted": stats["symbols"],
        "classes": stats["classes"],
        "functions": stats["functions"],
        "methods": stats["methods"],
        "routes": stats["routes"],
        "dependencies_detected": stats["dependencies"],
        "documentation_pages_generated": len(result["pages"]),
        "diagrams_generated": sorted(result["diagrams"].keys()),
        "documentation_health_score": result["health"]["score"],
        "documentation_health_grade": result["health"]["grade"],
        "metric_coverage_percent": result["health"]["coverage"],
        "public_symbol_documentation_coverage_percent": next(
            (m["score"] for m in result["health"]["metrics"] if m["id"] == "symbol_coverage"), None
        ),
        "processing_seconds": round(elapsed, 3),
        "peak_python_memory_mb": round(peak / (1024 * 1024), 2),
        "mkdocs_strict_build": build["status"],
        "analysis_warnings": len(analysis_dict["warnings"]),
        "warnings_sample": analysis_dict["warnings"][:5],
        "expected_check": {},
    }
    if expected:
        checks = {}
        for key, want in expected.items():
            checks[key] = {"expected": want, "actual": record.get(key), "match": record.get(key) == want}
        record["expected_check"] = checks
    return record


def main() -> None:
    results = []
    targets = [
        ("sample-python", ROOT / "examples" / "sample-python", "bundled sample", {"files_analyzed": 8, "symbols_extracted": 24, "routes": 4, "dependencies_detected": 3}),
        ("sample-javascript", ROOT / "examples" / "sample-javascript", "bundled sample", {"files_analyzed": 4, "symbols_extracted": 9, "routes": 4, "dependencies_detected": 2}),
        ("sample-java", ROOT / "examples" / "sample-java", "bundled sample", {"files_analyzed": 5, "symbols_extracted": 16, "routes": 3, "dependencies_detected": 2}),
    ]
    for name, path, kind, expected in targets:
        rec = evaluate(name, path, kind, expected)
        results.append(rec)
        print(f"{name}: {rec['files_analyzed']}/{rec['files_discovered']} files, {rec['symbols_extracted']} symbols, "
              f"{rec['documentation_pages_generated']} pages, health {rec['documentation_health_score']}, build {rec['mkdocs_strict_build']}, {rec['processing_seconds']}s")

    # Self evaluation: Auto Documenter's own source repository.
    rec = evaluate("auto-documenter", ROOT, "own repository")
    results.append(rec)
    print(f"auto-documenter: {rec['files_analyzed']}/{rec['files_discovered']} files, {rec['symbols_extracted']} symbols, "
          f"{rec['documentation_pages_generated']} pages, health {rec['documentation_health_score']}, build {rec['mkdocs_strict_build']}, {rec['processing_seconds']}s")

    # Optional external public repository.
    external = sys.argv[1] if len(sys.argv) > 1 else "https://github.com/psf/requests"
    if external and "--no-external" not in sys.argv:
        tmp = Path(tempfile.mkdtemp(prefix="autodoc-eval-"))
        try:
            clone_url, owner, repo = clone_github(external, None, tmp / "repo")
            rec = evaluate(f"{owner}/{repo}", tmp / "repo", "external public GitHub repository")
            rec["source_url"] = clone_url
            results.append(rec)
            print(f"{owner}/{repo}: {rec['files_analyzed']}/{rec['files_discovered']} files, {rec['symbols_extracted']} symbols, "
                  f"{rec['documentation_pages_generated']} pages, health {rec['documentation_health_score']}, build {rec['mkdocs_strict_build']}, {rec['processing_seconds']}s")
        except Exception as exc:
            results.append({"name": external, "source_type": "external", "error": f"{type(exc).__name__}: {exc}"})
            print(f"external evaluation failed: {exc}")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    out = ROOT / "docs" / "evaluation_results.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
