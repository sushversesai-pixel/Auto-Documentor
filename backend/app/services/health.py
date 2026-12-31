"""Documentation health engine.

Reproducible score with documented rules. Metrics that cannot be measured are
marked "not_applicable" and their weight is redistributed across the measured
metrics. The score is an indicator of documentation completeness only. It does
not measure code quality, correctness or security.
"""
from __future__ import annotations

import re
from typing import Any

DEFAULT_WEIGHTS: dict[str, float] = {
    "symbol_coverage": 0.30,
    "essential_sections": 0.20,
    "params_returns": 0.15,
    "link_integrity": 0.15,
    "freshness": 0.10,
    "config_docs": 0.10,
}

METRIC_NAMES = {
    "symbol_coverage": "Public symbol documentation coverage",
    "essential_sections": "Essential documentation sections",
    "params_returns": "Parameter and return documentation",
    "link_integrity": "Internal link integrity",
    "freshness": "Documentation freshness",
    "config_docs": "Configuration documentation",
}

_METHODOLOGY = (
    "Each metric is scored from 0 to 100. Metrics that cannot be measured are marked "
    "not applicable. Their weight is redistributed proportionally across the measured "
    "metrics, so the reported score is the weighted average of measured metrics only. "
    "The score is a documentation health indicator. It does not prove code quality, "
    "correctness or security."
)

_PARAM_SECTION_RE = re.compile(
    r"(?:^|\n)\s*(Args|Arguments|Parameters|Params|Keyword Args|Keyword Arguments)\s*:\s*\n([\s\S]*?)(?=\n\s*\n|\n\s*(?:Returns|Return|Raises|Yields|Examples?|Attributes)\s*:|\Z)",
    re.IGNORECASE,
)


def _param_documented(doc: str, name: str) -> bool:
    if not doc or not name:
        return False
    if re.search(rf":param\s+(?:[\w\[\]., ]+\s+)?{re.escape(name)}\b", doc):
        return True
    if re.search(rf"@param\s+(?:\{{[^}}]*\}}\s+)?{re.escape(name)}\b", doc):
        return True
    for m in _PARAM_SECTION_RE.finditer(doc):
        section = m.group(2)
        if re.search(rf"^\s*\**{re.escape(name)}\**\s*(?:\([^)]*\))?\s*[:=]", section, re.MULTILINE):
            return True
    return False


def _return_required(sym: dict[str, Any]) -> bool:
    returns = (sym.get("returns") or "").strip()
    if not returns:
        return False
    return returns not in {"None", "none", "nil", "void", "NoReturn", "Never"}


def _return_documented(doc: str) -> bool:
    if not doc:
        return False
    if re.search(r":returns?\s*\S", doc, re.IGNORECASE):
        return True
    if re.search(r"@returns?\b", doc, re.IGNORECASE):
        return True
    return bool(re.search(r"(?:^|\n)\s*(?:Returns?|Return type|Yields?)\s*:\s*\S", doc, re.IGNORECASE))


def _readme_text(analysis: dict[str, Any]) -> str:
    for rel, text in analysis.get("docs", {}).items():
        if rel.lower().split("/")[-1].startswith("readme"):
            return text
    return ""


def _has_license(analysis: dict[str, Any]) -> bool:
    for rel in analysis.get("docs", {}):
        name = rel.lower().split("/")[-1]
        if name == "license" or name.startswith("license."):
            return True
    for f in analysis.get("files", []):
        name = f["path"].lower().split("/")[-1]
        if name == "license" or name.startswith("license."):
            return True
    return False


def _metric(metric_id: str, weight: float, score: float | None, detail: str, items: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {
        "id": metric_id,
        "name": METRIC_NAMES[metric_id],
        "weight": weight,
        "effective_weight": 0.0,
        "status": "measured" if score is not None else "not_applicable",
        "score": round(score, 2) if score is not None else None,
        "detail": detail,
        "items": items or [],
    }


def _symbol_coverage(analysis: dict[str, Any]) -> dict[str, Any]:
    public = [s for s in analysis.get("symbols", []) if s.get("is_public")]
    if not public:
        return _metric("symbol_coverage", DEFAULT_WEIGHTS["symbol_coverage"], None,
                       "No public symbols were found, so this metric is not applicable.", [])
    missing = [
        {"kind": s["kind"], "name": s["qualname"], "file": s["file"], "line": s["line"],
         "message": f"Public {s['kind']} '{s['qualname']}' has no docstring."}
        for s in public if not (s.get("doc") or "").strip()
    ]
    documented = len(public) - len(missing)
    score = documented / len(public) * 100
    return _metric("symbol_coverage", DEFAULT_WEIGHTS["symbol_coverage"], score,
                   f"{documented} of {len(public)} public symbols have source-authored documentation.", missing)


def _essential_sections(analysis: dict[str, Any]) -> dict[str, Any]:
    readme = _readme_text(analysis)
    lower = readme.lower()
    checks = {
        "readme_present": bool(readme.strip()),
        "installation_section": bool(re.search(r"^#{1,4}\s*.*(install|setup|getting started|quick start)", lower, re.MULTILINE) or re.search(r"\b(pip install|npm install|mvn install|composer install)\b", lower)),
        "usage_section": bool(re.search(r"^#{1,4}\s*.*(usage|example|quick start|run|getting started)", lower, re.MULTILINE)),
        "project_structure_section": bool(re.search(r"^#{1,4}\s*.*(structure|architecture|layout|modules|api)", lower, re.MULTILINE)),
        "license_file": _has_license(analysis),
    }
    missing = [{"check": k, "message": f"Essential documentation element '{k.replace('_', ' ')}' is missing."}
               for k, ok in checks.items() if not ok]
    score = (len(checks) - len(missing)) / len(checks) * 100
    return _metric("essential_sections", DEFAULT_WEIGHTS["essential_sections"], score,
                   f"{len(checks) - len(missing)} of {len(checks)} essential documentation elements are present.", missing)


def _params_returns(analysis: dict[str, Any]) -> dict[str, Any]:
    eligible = []
    items: list[dict[str, Any]] = []
    for sym in analysis.get("symbols", []):
        if sym["kind"] not in {"function", "method"} or not sym.get("is_public"):
            continue
        params = [p for p in sym.get("params", []) if p.get("name") not in {"self", "cls"}]
        needs_return = _return_required(sym)
        if not params and not needs_return:
            continue
        eligible.append(sym)
        doc = sym.get("doc") or ""
        missing_params = [p["name"] for p in params if not _param_documented(doc, p["name"])]
        if missing_params:
            items.append({
                "type": "missing_parameters", "name": sym["qualname"], "file": sym["file"], "line": sym["line"],
                "message": f"{sym['qualname']}: missing parameter description for {', '.join(missing_params)}.",
            })
        if needs_return and not _return_documented(doc):
            items.append({
                "type": "missing_return", "name": sym["qualname"], "file": sym["file"], "line": sym["line"],
                "message": f"{sym['qualname']}: missing return value documentation.",
            })
    if not eligible:
        return _metric("params_returns", DEFAULT_WEIGHTS["params_returns"], None,
                       "No public functions or methods require parameter or return documentation.", [])
    # Requirements count: every param and every required return.
    total = 0
    missing_count = 0
    for sym in eligible:
        doc = sym.get("doc") or ""
        params = [p for p in sym.get("params", []) if p.get("name") not in {"self", "cls"}]
        total += len(params) + (1 if _return_required(sym) else 0)
        missing_count += sum(1 for p in params if not _param_documented(doc, p["name"]))
        if _return_required(sym) and not _return_documented(doc):
            missing_count += 1
    total = max(total, 1)
    score = (total - missing_count) / total * 100
    return _metric("params_returns", DEFAULT_WEIGHTS["params_returns"], score,
                   f"{total - missing_count} of {total} parameter and return documentation requirements are met.", items)


_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")


def _link_integrity(pages: dict[str, str]) -> dict[str, Any]:
    if not pages:
        return _metric("link_integrity", DEFAULT_WEIGHTS["link_integrity"], None,
                       "No generated pages are available to check.", [])
    page_keys = set(pages.keys())
    total = 0
    broken: list[dict[str, Any]] = []
    for page, content in sorted(pages.items()):
        base = page.rsplit("/", 1)[0] if "/" in page else ""
        for m in _LINK_RE.finditer(content):
            target = m.group(1).strip().split()[0].strip("<>")
            if not target or target.startswith(("#", "http://", "https://", "mailto:", "tel:", "data:")):
                continue
            target = target.split("#", 1)[0]
            if not target or not target.endswith(".md"):
                if not target:
                    continue
            resolved = _normalize(base, target)
            total += 1
            if resolved is None or resolved not in page_keys:
                broken.append({"page": page, "target": target,
                               "message": f"Broken internal link in {page}: {target}"})
    if total == 0:
        return _metric("link_integrity", DEFAULT_WEIGHTS["link_integrity"], None,
                       "No internal links were found in the generated pages.", [])
    score = (total - len(broken)) / total * 100
    return _metric("link_integrity", DEFAULT_WEIGHTS["link_integrity"], score,
                   f"{total - len(broken)} of {total} internal links in generated pages resolve.", broken)


def _normalize(base: str, target: str) -> str | None:
    parts = [p for p in (base.split("/") if base else []) if p]
    for seg in target.split("/"):
        if seg in {"", "."}:
            continue
        if seg == "..":
            if not parts:
                return None
            parts.pop()
        else:
            parts.append(seg)
    return "/".join(parts)


def stale_pages(manifest: dict[str, Any] | None, analysis: dict[str, Any]) -> list[str]:
    """Pages whose recorded source hashes differ from the current analysis."""
    if not manifest:
        return []
    current = {f["path"]: f["sha256"] for f in analysis.get("files", [])}
    recorded = manifest.get("sources", {})
    stale = []
    for page, meta in manifest.get("pages", {}).items():
        if not meta.get("generated", True):
            continue
        sources = meta.get("sources", [])
        if not sources:
            # Pages without source lists depend on the whole repository.
            if recorded != current:
                stale.append(page)
            continue
        for src in sources:
            if src == "*":
                if recorded != current:
                    stale.append(page)
                    break
                continue
            if src not in current or current[src] != recorded.get(src):
                stale.append(page)
                break
            if src not in recorded:
                stale.append(page)
                break
    return sorted(set(stale))


def _freshness(manifest: dict[str, Any] | None, analysis: dict[str, Any]) -> dict[str, Any]:
    if not manifest or not manifest.get("pages"):
        return _metric("freshness", DEFAULT_WEIGHTS["freshness"], None,
                       "No generated documentation manifest exists.", [])
    generated = [p for p, m in manifest["pages"].items() if m.get("generated", True)]
    if not generated:
        return _metric("freshness", DEFAULT_WEIGHTS["freshness"], None,
                       "No generated pages exist in the manifest.", [])
    stale = stale_pages(manifest, analysis)
    items = [{"page": p, "message": f"Generated page '{p}' is out of date and should be regenerated."} for p in stale]
    score = (len(generated) - len(stale)) / len(generated) * 100
    return _metric("freshness", DEFAULT_WEIGHTS["freshness"], score,
                   f"{len(generated) - len(stale)} of {len(generated)} generated pages match the current sources.", items)


def _config_docs(analysis: dict[str, Any]) -> dict[str, Any]:
    config_vars = analysis.get("config_vars", [])
    if not config_vars:
        return _metric("config_docs", DEFAULT_WEIGHTS["config_docs"], None,
                       "No environment variable reads were detected in source code.", [])
    readme = _readme_text(analysis)
    source_docs = readme + "\n" + "\n".join(
        text for rel, text in analysis.get("docs", {}).items() if "env" in rel.lower()
    )
    missing = []
    for var in config_vars:
        name = var["name"]
        if not re.search(rf"\b{re.escape(name)}\b", source_docs):
            missing.append({"name": name, "file": var["file"], "line": var["line"],
                            "message": f"Configuration variable '{name}' is not documented in the README or an env example file."})
    score = (len(config_vars) - len(missing)) / len(config_vars) * 100
    return _metric("config_docs", DEFAULT_WEIGHTS["config_docs"], score,
                   f"{len(config_vars) - len(missing)} of {len(config_vars)} detected configuration variables are documented.", missing)


def evaluate_health(
    analysis: dict[str, Any],
    *,
    pages: dict[str, str] | None = None,
    manifest: dict[str, Any] | None = None,
) -> dict[str, Any]:
    pages = pages or {}
    metrics = [
        _symbol_coverage(analysis),
        _essential_sections(analysis),
        _params_returns(analysis),
        _link_integrity(pages),
        _freshness(manifest, analysis),
        _config_docs(analysis),
    ]
    measured = [m for m in metrics if m["status"] == "measured"]
    usable_weight = sum(m["weight"] for m in measured)
    if usable_weight > 0:
        for m in metrics:
            if m["status"] == "measured":
                m["effective_weight"] = round(m["weight"] / usable_weight, 4)
    score = sum(m["score"] * m["effective_weight"] for m in measured) if usable_weight > 0 else None
    recommendations = []
    for m in metrics:
        for item in m["items"]:
            rec = {"metric": m["id"], "message": item["message"]}
            if item.get("file"):
                rec["file"] = item["file"]
                rec["line"] = item.get("line")
            recommendations.append(rec)
    stale = stale_pages(manifest, analysis)
    return {
        "score": round(score, 1) if score is not None else None,
        "grade": _grade(score),
        "applicable_weight": round(usable_weight, 4),
        "coverage": round(usable_weight * 100, 1),
        "metrics": metrics,
        "recommendations": recommendations,
        "missing_docs": [
            r for r in recommendations if r["metric"] in {"symbol_coverage", "params_returns", "config_docs"}
        ],
        "broken_links": next((m["items"] for m in metrics if m["id"] == "link_integrity"), []),
        "stale_pages": stale,
        "weights": dict(DEFAULT_WEIGHTS),
        "methodology": _METHODOLOGY,
        "disclaimer": "Documentation health is an indicator of documentation completeness, not proof of code quality, correctness or security.",
    }


def _grade(score: float | None) -> str:
    if score is None:
        return "not available"
    if score >= 85:
        return "strong"
    if score >= 70:
        return "good"
    if score >= 50:
        return "fair"
    return "needs work"
