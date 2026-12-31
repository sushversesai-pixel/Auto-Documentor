"""Safe export builders for generated documentation."""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path
from typing import Any

from .mkdocs_builder import write_mkdocs_config
from .projects import diagrams_dir, docs_dir, project_root, sanitize_filename


def _add_directory(zf: zipfile.ZipFile, directory: Path, prefix: str = "") -> None:
    if not directory.is_dir():
        return
    for path in sorted(directory.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        rel = path.relative_to(directory).as_posix()
        zf.write(path, f"{prefix}{rel}")


def _init_zip(project: dict[str, Any]) -> tuple[io.BytesIO, zipfile.ZipFile, str]:
    slug = sanitize_filename(project["name"])
    buffer = io.BytesIO()
    zf = zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED)
    return buffer, zf, slug


def export_zip(project: dict[str, Any], kind: str, *, format: str = "json") -> tuple[bytes, str, str]:
    """Return (bytes, filename, media_type) for the requested export.

    kind: markdown | mkdocs | site | diagrams | health | all
    """
    pid = project["id"]
    slug = sanitize_filename(project["name"])
    ddir = docs_dir(pid)
    root = project_root(pid)

    if kind == "health":
        health = project.get("health") or {}
        if format == "md":
            # Health report in Markdown, derived from the stored health result.
            lines = [f"# Documentation Health Report: {slug}", ""]
            lines.append(f"- Score: {health.get('score')} / 100 ({health.get('grade')})")
            lines.append(f"- Applicable weight: {health.get('coverage')}%")
            lines.append("")
            lines.append("| Metric | Weight | Effective weight | Status | Score |")
            lines.append("| --- | --- | --- | --- | --- |")
            for m in health.get("metrics", []):
                lines.append(
                    f"| {m['name']} | {m['weight'] * 100:.0f}% | {m['effective_weight'] * 100:.1f}% | "
                    f"{m['status']} | {m['score'] if m['score'] is not None else 'n/a'} |"
                )
            lines += ["", "## Recommendations", ""]
            for rec in health.get("recommendations", [])[:200]:
                loc = f" ({rec['file']}:{rec.get('line')})" if rec.get("file") else ""
                lines.append(f"- {rec['message']}{loc}")
            lines += ["", health.get("methodology", ""), "", health.get("disclaimer", ""), ""]
            return "\n".join(lines).encode("utf-8"), f"{slug}-documentation-health.md", "text/markdown; charset=utf-8"
        payload = json.dumps(health, indent=2, sort_keys=True).encode("utf-8")
        return payload, f"{slug}-documentation-health.json", "application/json"

    if kind == "mkdocs":
        pages = sorted((project.get("manifest") or {}).get("pages", {}).keys())
        cfg_path = write_mkdocs_config(
            root, ddir, project["name"], pages,
            theme=(project.get("settings") or {}).get("theme", "light"),
            accent=(project.get("settings") or {}).get("accent", "teal"),
        )
        return cfg_path.read_bytes(), f"{slug}-mkdocs.yml", "application/x-yaml"

    if kind == "site":
        site = root / "site"
        if not (site / "index.html").is_file():
            return b"", "", ""
        buffer, zf, slug = _init_zip(project)
        with zf:
            _add_directory(zf, site, "site/")
        return buffer.getvalue(), f"{slug}-site.zip", "application/zip"

    buffer, zf, slug = _init_zip(project)
    with zf:
        if kind == "markdown":
            for md in sorted(ddir.rglob("*.md")):
                if md.is_file() and not md.is_symlink():
                    zf.write(md, md.relative_to(ddir).as_posix())
        elif kind == "diagrams":
            ddir_d = diagrams_dir(pid)
            if ddir_d.is_dir():
                for mmd in sorted(ddir_d.glob("*.mmd")):
                    zf.write(mmd, f"diagrams/{mmd.name}")
        elif kind == "all":
            for md in sorted(ddir.rglob("*.md")):
                if md.is_file() and not md.is_symlink():
                    zf.write(md, f"docs/{md.relative_to(ddir).as_posix()}")
            pages = sorted((project.get("manifest") or {}).get("pages", {}).keys())
            cfg_path = write_mkdocs_config(
                root, ddir, project["name"], pages,
                theme=(project.get("settings") or {}).get("theme", "light"),
                accent=(project.get("settings") or {}).get("accent", "teal"),
            )
            zf.write(cfg_path, "mkdocs.yml")
            ddir_d = diagrams_dir(pid)
            if ddir_d.is_dir():
                for mmd in sorted(ddir_d.glob("*.mmd")):
                    zf.write(mmd, f"diagrams/{mmd.name}")
            health = project.get("health") or {}
            zf.writestr("documentation-health.json", json.dumps(health, indent=2, sort_keys=True))
            zf.writestr("README.txt", "This archive contains documentation generated by Auto Documenter.\n"
                        "Build the site with: mkdocs build --strict -f mkdocs.yml\n"
                        "The mkdocs.yml file is generated by Auto Documenter and is safe to review before use.\n")
        else:
            raise ValueError("Unsupported export type")
    names = {
        "markdown": f"{slug}-markdown.zip",
        "diagrams": f"{slug}-diagrams.zip",
        "all": f"{slug}-documentation.zip",
    }
    return buffer.getvalue(), names[kind], "application/zip"
