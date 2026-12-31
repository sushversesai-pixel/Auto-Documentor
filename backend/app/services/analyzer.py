"""Repository scanning and analysis orchestration.

All input is treated as untrusted data. Files are read as bytes and decoded
with replacement; nothing from the repository is ever imported or executed.
"""
from __future__ import annotations

import hashlib
import os
import stat
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from ..analyzers import analyze_java, analyze_js, analyze_python
from ..analyzers.base import ModuleInfo, to_dict
from ..analyzers.manifests import extract_readme_commands, parse_manifest
from ..core.config import Limits
from ..core.config import limits as get_limits
from ..security.secrets import contains_secret, is_sensitive_path, redact_text

EXTENSIONS: dict[str, str] = {
    ".py": "Python",
    ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".ts": "TypeScript", ".tsx": "TypeScript",
    ".java": "Java",
}
OTHER_EXTENSIONS: dict[str, str] = {
    ".go": "Go", ".rs": "Rust", ".rb": "Ruby", ".php": "PHP", ".cs": "C#",
    ".c": "C", ".h": "C", ".cpp": "C++", ".hpp": "C++", ".kt": "Kotlin",
    ".swift": "Swift", ".scala": "Scala", ".sql": "SQL", ".sh": "Shell",
}
MANIFEST_NAMES = {"requirements.txt", "pyproject.toml", "package.json", "pom.xml", "build.gradle", "build.gradle.kts"}
DOC_NAMES = {"readme.md", "readme.rst", "readme.txt", "contributing.md", "license", "license.md", "license.txt", "changelog.md"}

EXCLUDED_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "venv", ".venv", "env", "__pycache__",
    "dist", "build", "out", "target", ".next", ".nuxt", "coverage", ".coverage",
    ".tox", ".mypy_cache", ".pytest_cache", ".ruff_cache", ".idea", ".vscode",
    "vendor", "site", "generated-docs", "bower_components", ".gradle", "bin", "obj",
}
BINARY_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".svgz", ".pdf", ".zip",
    ".gz", ".tar", ".tgz", ".7z", ".rar", ".jar", ".war", ".class", ".exe", ".dll",
    ".so", ".dylib", ".o", ".a", ".pyc", ".pyo", ".woff", ".woff2", ".ttf", ".otf",
    ".mp3", ".mp4", ".mov", ".avi", ".wav", ".sqlite", ".db", ".bin", ".wasm",
}
TEST_DIR_NAMES = {"tests", "test", "__tests__", "spec"}


@dataclass
class FileEntry:
    path: str
    language: str
    size: int
    sha256: str
    lines: int = 0
    analyzed: bool = False
    parse_status: str = "ok"
    error: str | None = None


@dataclass
class RepositoryAnalysis:
    name: str
    source_url: str | None = None
    revision: str | None = None
    files: list[dict[str, Any]] = field(default_factory=list)
    modules: list[dict[str, Any]] = field(default_factory=list)
    symbols: list[dict[str, Any]] = field(default_factory=list)
    routes: list[dict[str, Any]] = field(default_factory=list)
    dependencies: list[dict[str, Any]] = field(default_factory=list)
    entry_points: list[dict[str, Any]] = field(default_factory=list)
    config_vars: list[dict[str, Any]] = field(default_factory=list)
    languages: dict[str, int] = field(default_factory=dict)
    files_by_language: dict[str, int] = field(default_factory=dict)
    docs: dict[str, str] = field(default_factory=dict)
    readme_commands: list[dict[str, Any]] = field(default_factory=list)
    test_files: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    excluded: dict[str, int] = field(default_factory=dict)
    redacted_files: int = 0
    stats: dict[str, Any] = field(default_factory=dict)
    analysis_seconds: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["config_hash"] = self.config_hash()
        return data

    def config_hash(self) -> str:
        keys = ["name", "revision", "files", "symbols", "dependencies"]
        payload = repr([self._hash_input(k) for k in keys]).encode()
        return hashlib.sha256(payload).hexdigest()

    def _hash_input(self, key: str) -> Any:
        if key == "files":
            return [(f["path"], f["sha256"]) for f in self.files]
        if key == "symbols":
            return [(s["qualname"], s["file"], s["line"], s["doc"], s.get("summary", "")) for s in self.symbols]
        if key == "dependencies":
            return [(d["name"], d.get("version"), d["manager"]) for d in self.dependencies]
        return getattr(self, key)


def _sha256_file(path: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            size += len(chunk)
            h.update(chunk)
            if size > 50 * 1024 * 1024:
                break
    return h.hexdigest(), size


def _is_within(root: Path, target: Path) -> bool:
    try:
        target.resolve().relative_to(root.resolve())
        return True
    except Exception:
        return False


def iter_repository_files(root: Path, extra_excludes: set[str] | None = None) -> tuple[list[Path], dict[str, int], list[str]]:
    """Walk a repository safely. Return (files, excluded_counts, warnings)."""
    root = root.resolve()
    extra = {e.strip().strip("/") for e in (extra_excludes or set()) if e and e.strip()}
    files: list[Path] = []
    excluded: dict[str, int] = {}
    warnings: list[str] = []

    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        current = Path(dirpath)
        keep_dirs = []
        for d in sorted(dirnames):
            if d in EXCLUDED_DIRS or d.startswith(".") and d not in {".github"}:
                excluded["excluded_directory"] = excluded.get("excluded_directory", 0) + 1
                continue
            full = current / d
            rel = full.relative_to(root).as_posix()
            if rel in extra or d in extra:
                excluded["config_excluded"] = excluded.get("config_excluded", 0) + 1
                continue
            if full.is_symlink():
                excluded["symlink"] = excluded.get("symlink", 0) + 1
                continue
            keep_dirs.append(d)
        dirnames[:] = keep_dirs

        for fname in sorted(filenames):
            full = current / fname
            rel = full.relative_to(root).as_posix()
            try:
                st = full.lstat()
            except OSError:
                continue
            if stat.S_ISLNK(st.st_mode) or full.is_symlink():
                excluded["symlink"] = excluded.get("symlink", 0) + 1
                continue
            if not stat.S_ISREG(st.st_mode):
                excluded["not_regular_file"] = excluded.get("not_regular_file", 0) + 1
                continue
            if rel in extra or fname in extra or any(part in extra for part in rel.split("/")):
                excluded["config_excluded"] = excluded.get("config_excluded", 0) + 1
                continue
            if is_sensitive_path(rel):
                excluded["sensitive_file"] = excluded.get("sensitive_file", 0) + 1
                continue
            if full.suffix.lower() in BINARY_SUFFIXES:
                excluded["binary"] = excluded.get("binary", 0) + 1
                continue
            files.append(full)
    return files, excluded, warnings


def analyze_repository(
    root: Path,
    name: str,
    *,
    source_url: str | None = None,
    revision: str | None = None,
    extra_excludes: set[str] | None = None,
    lim: Limits | None = None,
) -> RepositoryAnalysis:
    lim = lim or get_limits()
    started = time.monotonic()
    root = root.resolve()
    analysis = RepositoryAnalysis(name=name, source_url=source_url, revision=revision)
    all_paths, excluded, _ = iter_repository_files(root, extra_excludes)
    analysis.excluded = excluded

    total_bytes = 0
    analyzed_files = 0
    total_modules = 0

    for path in all_paths:
        rel = path.relative_to(root).as_posix()
        if len(analysis.files) >= lim.max_files:
            analysis.warnings.append(f"File limit ({lim.max_files}) reached; remaining files were skipped.")
            break
        if time.monotonic() - started > lim.max_analysis_seconds:
            analysis.warnings.append("Analysis time limit reached; remaining files were skipped.")
            break
        try:
            size = path.stat().st_size
        except OSError:
            continue
        if size > lim.max_file_bytes:
            analysis.warnings.append(f"Skipped large file: {rel} ({size} bytes)")
            analysis.excluded["too_large"] = analysis.excluded.get("too_large", 0) + 1
            continue
        if total_bytes + size > lim.max_total_bytes:
            analysis.warnings.append("Repository size limit reached; remaining files were skipped.")
            break
        try:
            raw = path.read_bytes()
        except OSError:
            analysis.warnings.append(f"Could not read file: {rel}")
            continue
        total_bytes += size
        if b"\x00" in raw[:2048]:
            analysis.excluded["binary"] = analysis.excluded.get("binary", 0) + 1
            continue
        sha = hashlib.sha256(raw).hexdigest()
        source = raw.decode("utf-8", errors="replace")
        suffix = path.suffix.lower()
        language = EXTENSIONS.get(suffix)

        entry = FileEntry(path=rel, language=language or OTHER_EXTENSIONS.get(suffix, "Other"), size=size, sha256=sha)
        entry.lines = source.count("\n") + (1 if source and not source.endswith("\n") else 0)

        # Documentation and manifests are read even if not a source language.
        if path.name.lower() in MANIFEST_NAMES:
            try:
                deps = parse_manifest(rel, source)
                analysis.dependencies.extend(asdict(d) for d in deps)
            except Exception:
                analysis.warnings.append(f"Could not parse manifest: {rel}")
        if path.name.lower() in DOC_NAMES:
            cleaned, _ = redact_text(source)
            analysis.docs[rel] = cleaned[:20000]
            if path.name.lower().startswith("readme"):
                analysis.readme_commands = extract_readme_commands(cleaned)
        if "/" in rel and any(part.lower() in TEST_DIR_NAMES for part in rel.split("/")[:-1]) or \
                path.name.lower().startswith("test_") or path.name.lower().endswith(("_test.py", ".test.ts", ".test.js", ".spec.ts", ".spec.js", "test.java")):
            analysis.test_files.append(rel)

        if language is None:
            entry.analyzed = False
            entry.parse_status = "unsupported"
            analysis.files.append(asdict(entry))
            continue

        try:
            if language == "Python":
                mod: ModuleInfo = analyze_python(source, rel)
            elif language in {"JavaScript", "TypeScript"}:
                mod = analyze_js(source, rel)
            else:
                mod = analyze_java(source, rel)
        except Exception as exc:  # Defensive: one bad file must not fail the repository.
            entry.analyzed = True
            entry.parse_status = "error"
            entry.error = f"Analyzer error: {type(exc).__name__}"
            analysis.files.append(asdict(entry))
            analysis.warnings.append(f"Analyzer error in {rel}: {type(exc).__name__}")
            continue

        mod.sha256 = sha
        mod.size = size
        mod.lines = entry.lines
        if not mod.error and contains_secret(source):
            # Mark documents whose docstrings may contain secrets; docstrings are redacted by analyzers.
            mod.redacted = True
        if mod.redacted:
            analysis.redacted_files += 1
        entry.analyzed = True
        entry.parse_status = mod.parse_status
        entry.error = mod.error
        analysis.files.append(asdict(entry))
        analyzed_files += 1
        total_modules += 1
        analysis.languages[language] = analysis.languages.get(language, 0) + 1
        analysis.modules.append(to_dict(mod))
        analysis.symbols.extend(to_dict(s) for s in mod.symbols)
        analysis.routes.extend(to_dict(r) for r in mod.routes)
        analysis.config_vars.extend(mod.config_vars)
        if mod.parse_status == "error":
            analysis.warnings.append(f"Could not parse {rel}: {mod.error}")
        elif mod.parse_status == "partial":
            analysis.warnings.append(f"Partial analysis for {rel}: {mod.error}")
        if mod.has_main:
            analysis.entry_points.append({"type": "main_block", "file": rel, "module": mod.module})
        if mod.language == "Python" and path.name == "__init__.py":
            pass

    # package.json "main"/"scripts" entry points
    for rel, text in analysis.docs.items():
        pass
    pkg = root / "package.json"
    if pkg.is_file():
        try:
            import json
            data = json.loads(pkg.read_text(encoding="utf-8", errors="replace"))
            if isinstance(data, dict):
                if isinstance(data.get("main"), str):
                    analysis.entry_points.append({"type": "package_main", "file": data["main"]})
                for script in ("dev", "start"):
                    val = (data.get("scripts") or {}).get(script) if isinstance(data.get("scripts"), dict) else None
                    if isinstance(val, str):
                        analysis.entry_points.append({"type": f"npm_{script}", "command": val[:200]})
        except Exception:
            analysis.warnings.append("Could not parse package.json entry points")

    # Deduplicate dependencies
    seen = set()
    unique_deps = []
    for dep in analysis.dependencies:
        key = (dep["name"].lower(), dep.get("version"), dep["manager"], dep["source_file"])
        if key not in seen:
            seen.add(key)
            unique_deps.append(dep)
    analysis.dependencies = sorted(unique_deps, key=lambda d: (d["manager"], d["name"].lower(), d["source_file"]))

    # Deduplicate config vars
    seen_cfg = set()
    cfg = []
    for var in sorted(analysis.config_vars, key=lambda v: (v["name"], v["file"], v["line"])):
        if var["name"] not in seen_cfg:
            seen_cfg.add(var["name"])
            cfg.append(var)
    analysis.config_vars = cfg

    analysis.symbols.sort(key=lambda s: (s["file"], s["line"], s["kind"], s["qualname"]))
    analysis.routes.sort(key=lambda r: (r["file"], r["line"], r["path"]))
    analysis.files.sort(key=lambda f: f["path"])
    analysis.modules.sort(key=lambda m: m["path"])

    total_files = len(analysis.files)
    analysis.stats = {
        "total_files": total_files,
        "analyzed_files": analyzed_files,
        "files_by_language": dict(sorted(analysis.languages.items())),
        "languages": len(analysis.languages),
        "modules": total_modules,
        "symbols": len(analysis.symbols),
        "classes": sum(1 for s in analysis.symbols if s["kind"] == "class"),
        "functions": sum(1 for s in analysis.symbols if s["kind"] == "function"),
        "methods": sum(1 for s in analysis.symbols if s["kind"] == "method"),
        "public_symbols": sum(1 for s in analysis.symbols if s["is_public"]),
        "documented_public_symbols": sum(1 for s in analysis.symbols if s["is_public"] and s["doc"]),
        "routes": len(analysis.routes),
        "dependencies": len(analysis.dependencies),
        "warnings": len(analysis.warnings),
        "redacted_files": analysis.redacted_files,
    }
    analysis.analysis_seconds = round(time.monotonic() - started, 3)
    return analysis
