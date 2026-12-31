"""Mermaid diagram generation from extracted relationships.

All labels come from untrusted repository content, so they are sanitized and
quoted. Identifiers are generated (m0, m1, ...) and never come from labels.
Edges only use relationships extracted by the static analyzers.
"""
from __future__ import annotations

import re
from typing import Any

MAX_LABEL = 48


def safe_label(text: str, max_len: int = MAX_LABEL) -> str:
    """Make a label safe for a quoted Mermaid node label."""
    text = str(text)
    text = re.sub(r"[\r\n\t]+", " ", text)
    text = text.replace("`", "").replace('"', "'").replace("#", " ")
    text = re.sub(r"[<>|{}]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_len:
        text = text[: max_len - 3].rstrip() + "..."
    return text or "unnamed"


class _NodeMap:
    def __init__(self) -> None:
        self._ids: dict[str, str] = {}

    def id_for(self, key: str) -> str:
        if key not in self._ids:
            self._ids[key] = f"m{len(self._ids)}"
        return self._ids[key]


def _module_stem_map(modules: list[dict[str, Any]]) -> dict[str, str]:
    """Map importable names to module paths (relative imports only)."""
    lookup: dict[str, str] = {}
    for mod in modules:
        path = mod["path"]
        dotted = mod["module"]
        lookup[dotted] = path
        # Common package prefixes, e.g. "backend.app.services.analyzer" and "app.services.analyzer"
        parts = dotted.split(".")
        for i in range(1, len(parts)):
            lookup[".".join(parts[i:])] = path
    return lookup


def _resolve_import(source_module: dict[str, Any], target: str, lookup: dict[str, str]) -> str | None:
    target = target.strip()
    if not target:
        return None
    if target.startswith("."):
        # Relative import: resolve against the source module's package.
        dots = len(target) - len(target.lstrip("."))
        rest = target.lstrip(".")
        base_parts = source_module["module"].split(".")
        # Remove file name and (dots-1) parent packages.
        base_parts = base_parts[: max(0, len(base_parts) - dots)]
        if source_module["path"].endswith("__init__.py") and base_parts:
            base_parts = base_parts[: max(0, len(base_parts) - dots + 1)]
        candidate = ".".join([p for p in base_parts + ([rest] if rest else []) if p])
        return lookup.get(candidate)
    if target in lookup:
        resolved = lookup[target]
        return resolved if resolved != source_module["path"] else None
    # Try progressively shorter prefixes for "import a.b.c".
    parts = target.split(".")
    for i in range(len(parts), 0, -1):
        candidate = ".".join(parts[:i])
        if candidate in lookup:
            resolved = lookup[candidate]
            return resolved if resolved != source_module["path"] else None
    return None


def module_dependencies(analysis: dict[str, Any]) -> list[tuple[str, str]]:
    modules = analysis.get("modules", [])
    lookup = _module_stem_map(modules)
    edges: set[tuple[str, str]] = set()
    for mod in modules:
        for imp in mod.get("imports", []):
            target = _resolve_import(mod, imp, lookup)
            if target and target != mod["path"]:
                edges.add((mod["path"], target))
    return sorted(edges)


def module_dependency_diagram(analysis: dict[str, Any], max_nodes: int = 25) -> str | None:
    modules = analysis.get("modules", [])
    if not modules:
        return None
    edges = module_dependencies(analysis)
    nodes = sorted({e[0] for e in edges} | {e[1] for e in edges})
    if len(edges) == 0:
        # No internal imports detected: show modules grouped by directory.
        groups: dict[str, list[str]] = {}
        for mod in modules:
            top = mod["path"].split("/")[0] if "/" in mod["path"] else "."
            groups.setdefault(top, []).append(mod["path"])
        nm = _NodeMap()
        lines = ["flowchart LR", "  %% Modules grouped by directory (no internal imports detected)"]
        for group in sorted(groups)[:max_nodes]:
            nid = nm.id_for("g:" + group)
            lines.append(f'  {nid}["{safe_label(group)} ({len(groups[group])} files)"]')
        return "\n".join(lines)

    lines = ["flowchart LR"]
    nm = _NodeMap()
    if len(nodes) > max_nodes:
        # Group by directory to keep the diagram readable.
        group_edges: set[tuple[str, str]] = set()
        for src, dst in edges:
            gs = src.split("/")[0] if "/" in src else "."
            gd = dst.split("/")[0] if "/" in dst else "."
            if gs != gd:
                group_edges.add((gs, gd))
        lines.append("  %% Grouped by top-level directory to keep the diagram readable")
        for gs, gd in sorted(group_edges)[:max_nodes * 2]:
            a = nm.id_for("g:" + gs)
            b = nm.id_for("g:" + gd)
            lines.append(f'  {a}["{safe_label(gs)}"] --> {b}["{safe_label(gd)}"]')
    else:
        for src, dst in edges:
            a = nm.id_for(src)
            b = nm.id_for(dst)
            lines.append(f'  {a}["{safe_label(src)}"] --> {b}["{safe_label(dst)}"]')
    return "\n".join(lines)


def package_relationship_diagram(analysis: dict[str, Any], max_nodes: int = 25) -> str | None:
    edges = module_dependencies(analysis)
    if not edges:
        return None
    def pkg(path: str) -> str:
        parts = path.split("/")
        return parts[0] if len(parts) > 1 else "(root)"
    group_edges = sorted({(pkg(a), pkg(b)) for a, b in edges if pkg(a) != pkg(b)})
    if not group_edges:
        return None
    nm = _NodeMap()
    lines = ["flowchart LR", "  %% Package relationships (inferred from internal imports)"]
    for a, b in group_edges[:max_nodes * 2]:
        lines.append(f'  {nm.id_for("p:" + a)}["{safe_label(a)}"] --> {nm.id_for("p:" + b)}["{safe_label(b)}"]')
    return "\n".join(lines)


def class_inheritance_diagram(analysis: dict[str, Any], max_nodes: int = 25) -> str | None:
    classes = [s for s in analysis.get("symbols", []) if s["kind"] == "class" and s.get("bases")]
    if not classes:
        return None
    known = {s["name"] for s in analysis.get("symbols", []) if s["kind"] == "class"}
    nm = _NodeMap()
    lines = ["flowchart BT", "  %% Solid arrows: inheritance found in source. Dashed: base class outside analyzed files (inferred)."]
    count = 0
    for cls in sorted(classes, key=lambda c: (c["file"], c["line"])):
        if count >= max_nodes:
            break
        child_id = nm.id_for("c:" + cls["file"] + ":" + cls["qualname"])
        lines.append(f'  {child_id}["{safe_label(cls["name"])}"]')
        for base in cls.get("bases", []):
            base_name = base.split(".")[-1].split("[")[0]
            if not base_name:
                continue
            base_id = nm.id_for("c:base:" + base_name)
            if base_name in known:
                if base_id == child_id:
                    continue
                lines.append(f'  {base_id}["{safe_label(base_name)}"]')
                lines.append(f"  {child_id} --> {base_id}")
            else:
                lines.append(f'  {base_id}(["{safe_label(base_name)} (external)"])')
                lines.append(f"  {child_id} -.-> {base_id}")
            count += 1
    return "\n".join(lines) if len(lines) > 1 else None


def route_map_diagram(analysis: dict[str, Any], max_nodes: int = 25) -> str | None:
    routes = analysis.get("routes", [])
    if not routes:
        return None
    nm = _NodeMap()
    lines = ["flowchart LR", "  %% API routes extracted from framework decorators"]
    for route in sorted(routes, key=lambda r: (r["path"], r["method"], r["file"], r["line"]))[:max_nodes]:
        rid = nm.id_for("r:" + route["method"] + ":" + route["path"])
        label = f'{route["method"]} {route["path"]}'
        lines.append(f'  {rid}["{safe_label(label, 60)}"]')
        handler = route.get("handler") or ""
        hid = nm.id_for("h:" + handler + ":" + route["file"])
        lines.append(f'  {rid} --> {hid}["{safe_label(handler, 60)}"]')
    if len(routes) > max_nodes:
        lines.append(f"  %% {len(routes) - max_nodes} more routes omitted")
    return "\n".join(lines)


def architecture_overview_diagram(analysis: dict[str, Any], max_nodes: int = 25) -> str | None:
    routes = analysis.get("routes", [])
    modules = analysis.get("modules", [])
    deps = analysis.get("dependencies", [])
    if not modules:
        return None
    def pkg(path: str) -> str:
        parts = path.split("/")
        return parts[0] if len(parts) > 1 else "(root)"
    packages = sorted({pkg(m["path"]) for m in modules})
    ext = sorted({d["name"] for d in deps})
    nm = _NodeMap()
    lines = [
        "flowchart TB",
        "  %% High-level architecture inferred from static analysis.",
        "  %% Edges show import and route relationships found in source, not runtime calls.",
    ]
    routes_shown = sorted(routes, key=lambda r: (r["path"], r["method"]))[: max(1, min(6, max_nodes // 4))] if routes else []
    if routes_shown:
        lines.append('  subgraph api["API routes"]')
        for route in routes_shown:
            rid = nm.id_for("r:" + route["method"] + ":" + route["path"])
            lines.append(f'    {rid}["{safe_label(route["method"] + " " + route["path"], 40)}"]')
        lines.append("  end")
    pkg_slice = packages[: max(1, min(8, max_nodes - len(routes_shown) - len(ext[:6])))]
    lines.append('  subgraph pkgs["Modules (grouped by directory)"]')
    for p in pkg_slice:
        lines.append(f'    {nm.id_for("p:" + p)}["{safe_label(p)}"]')
    lines.append("  end")
    if ext:
        lines.append('  subgraph deps["External dependencies"]')
        for dep in ext[:6]:
            lines.append(f'    {nm.id_for("e:" + dep)}["{safe_label(dep)}"]')
        lines.append("  end")
    file_pkg = {m["path"]: pkg(m["path"]) for m in modules}
    for route in routes_shown:
        p = file_pkg.get(route["file"])
        if p in pkg_slice:
            lines.append(f'  {nm.id_for("r:" + route["method"] + ":" + route["path"])} --> {nm.id_for("p:" + p)}')
    # package -> external dependency (by import name match)
    dep_names = {d["name"].lower() for d in deps}
    for mod in modules:
        p = pkg(mod["path"])
        if p not in pkg_slice:
            continue
        for imp in mod.get("imports", []):
            top = imp.lstrip(".").split(".")[0].lower()
            if top in dep_names and top in {e.lower() for e in ext[:6]}:
                ext_match = next(e for e in ext[:6] if e.lower() == top)
                lines.append(f'  {nm.id_for("p:" + p)} --> {nm.id_for("e:" + ext_match)}')
    # package -> package edges
    for a, b in sorted({(pkg(x), pkg(y)) for x, y in module_dependencies(analysis)}):
        if a != b and a in pkg_slice and b in pkg_slice:
            lines.append(f'  {nm.id_for("p:" + a)} --> {nm.id_for("p:" + b)}')
    # dedupe lines preserving order
    seen = set()
    out = []
    for line in lines:
        if line in seen:
            continue
        seen.add(line)
        out.append(line)
    return "\n".join(out)


def build_all_diagrams(analysis: dict[str, Any], max_nodes: int = 25) -> dict[str, str]:
    diagrams: dict[str, str] = {}
    mapping = {
        "module-dependencies": module_dependency_diagram,
        "packages": package_relationship_diagram,
        "class-inheritance": class_inheritance_diagram,
        "api-routes": route_map_diagram,
        "architecture-overview": architecture_overview_diagram,
    }
    for name, fn in mapping.items():
        try:
            result = fn(analysis, max_nodes)
        except Exception:
            result = None
        if result:
            diagrams[name] = result
    return diagrams
