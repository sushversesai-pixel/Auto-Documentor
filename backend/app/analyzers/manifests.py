"""Parsers for dependency manifests and configuration files."""
from __future__ import annotations

import json
import re
import tomllib
from dataclasses import asdict, dataclass
from pathlib import PurePosixPath

import defusedxml.ElementTree as ET


@dataclass
class Dependency:
    name: str
    version: str | None
    manager: str
    source_file: str
    scope: str = "runtime"


def _clean_python_req(line: str) -> Dependency | None:
    line = line.split("#", 1)[0].strip()
    if not line or line.startswith(("-", "git+", "http://", "https://", ".")):
        return None
    m = re.match(r"^([A-Za-z0-9_.\-\[\]]+)\s*(.*)$", line)
    if not m:
        return None
    name = m.group(1).split("[")[0]
    version = m.group(2).strip() or None
    return Dependency(name=name, version=version, manager="pip", source_file="")


def parse_requirements(text: str, rel_path: str) -> list[Dependency]:
    out = []
    for line in text.splitlines():
        dep = _clean_python_req(line)
        if dep:
            dep.source_file = rel_path
            out.append(dep)
    return out


def parse_pyproject(text: str, rel_path: str) -> list[Dependency]:
    out: list[Dependency] = []
    try:
        data = tomllib.loads(text)
    except Exception:
        return out
    project = data.get("project", {})
    for raw in project.get("dependencies", []) or []:
        if isinstance(raw, str):
            dep = _clean_python_req(raw)
            if dep:
                dep.source_file = rel_path
                out.append(dep)
    for group, items in (project.get("optional-dependencies", {}) or {}).items():
        for raw in items or []:
            if isinstance(raw, str):
                dep = _clean_python_req(raw)
                if dep:
                    dep.source_file = rel_path
                    dep.scope = f"optional:{group}"
                    out.append(dep)
    poetry = data.get("tool", {}).get("poetry", {})
    for name, spec in (poetry.get("dependencies", {}) or {}).items():
        if name.lower() == "python":
            continue
        version = spec if isinstance(spec, str) else (spec.get("version") if isinstance(spec, dict) else None)
        out.append(Dependency(name=name, version=version, manager="poetry", source_file=rel_path))
    return out


def parse_package_json(text: str, rel_path: str) -> list[Dependency]:
    out: list[Dependency] = []
    try:
        data = json.loads(text)
    except Exception:
        return out
    if not isinstance(data, dict):
        return out
    for section, scope in (("dependencies", "runtime"), ("devDependencies", "dev"), ("peerDependencies", "peer")):
        deps = data.get(section)
        if isinstance(deps, dict):
            for name, version in deps.items():
                if isinstance(name, str):
                    out.append(Dependency(
                        name=name, version=str(version) if version is not None else None,
                        manager="npm", source_file=rel_path, scope=scope,
                    ))
    return out


def parse_pom_xml(text: str, rel_path: str) -> list[Dependency]:
    out: list[Dependency] = []
    try:
        root = ET.fromstring(text)
    except Exception:
        return out
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag != "dependency":
            continue
        values: dict[str, str] = {}
        for child in elem:
            values[child.tag.split("}")[-1]] = (child.text or "").strip()
        group = values.get("groupId")
        artifact = values.get("artifactId")
        if not artifact:
            continue
        name = f"{group}:{artifact}" if group else artifact
        out.append(Dependency(
            name=name, version=values.get("version") or None, manager="maven",
            source_file=rel_path, scope=values.get("scope", "runtime"),
        ))
    return out


_GRADLE_DEP_RE = re.compile(
    r"""^\s*(\w+)\s*\(?\s*['"]([\w.\-]+):([\w.\-]+)(?::([\w.\-]+))?['"]""", re.MULTILINE
)


def parse_build_gradle(text: str, rel_path: str) -> list[Dependency]:
    out: list[Dependency] = []
    for m in _GRADLE_DEP_RE.finditer(text):
        scope = m.group(1).lower()
        if scope not in {"implementation", "api", "compile", "compileonly", "runtimeonly", "testimplementation", "annotationprocessor"}:
            continue
        out.append(Dependency(
            name=f"{m.group(2)}:{m.group(3)}", version=m.group(4), manager="gradle",
            source_file=rel_path,
            scope="dev" if scope.startswith("test") else "runtime",
        ))
    return out


def parse_manifest(rel_path: str, text: str) -> list[Dependency]:
    name = PurePosixPath(rel_path).name.lower()
    if name == "requirements.txt" or name.endswith(".txt") and name.startswith("requirements"):
        return parse_requirements(text, rel_path)
    if name == "pyproject.toml":
        return parse_pyproject(text, rel_path)
    if name == "package.json":
        return parse_package_json(text, rel_path)
    if name == "pom.xml":
        return parse_pom_xml(text, rel_path)
    if name in {"build.gradle", "build.gradle.kts"}:
        return parse_build_gradle(text, rel_path)
    return []


def dependency_dicts(deps: list[Dependency]) -> list[dict]:
    return [asdict(d) for d in deps]


def extract_readme_commands(readme_text: str) -> list[dict]:
    """Extract fenced shell code blocks from README as 'documented' usage hints.

    These are copied from the repository's own README, never invented.
    """
    blocks: list[dict] = []
    for m in re.finditer(r"```(?:bash|sh|shell|powershell|pwsh|console)?\n([\s\S]*?)```", readme_text):
        content = m.group(1).strip()
        if not content or len(content) > 1500:
            continue
        if re.search(r"^\s*(pip|npm|yarn|pnpm|mvn|gradle|python|uvicorn|docker|git|cd|poetry|flask|dotnet|go)\b", content, re.MULTILINE):
            blocks.append({"content": content})
        if len(blocks) >= 5:
            break
    return blocks
