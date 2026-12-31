"""JavaScript / TypeScript analyzer.

This is a lightweight static analyzer. It reads text with regular expressions
and brace matching; it never runs the code. Results are marked as statically
detected and results for complex syntax may be partial.
"""
from __future__ import annotations

import re
from pathlib import PurePosixPath

from ..security.secrets import redact_text
from .base import ModuleInfo, Parameter, Route, Symbol

_IMPORT_RE = re.compile(r"""(?:import\s+(?:[\w*{}\s,$]+\s+from\s+)?|require\(\s*|import\(\s*)['"]([^'"]+)['"]""")
_CLASS_RE = re.compile(r"(?:^|\n)\s*(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+([A-Za-z_$][\w$]*)(?:\s+extends\s+([\w$.]+))?")
_FUNC_RE = re.compile(
    r"(?:^|\n)\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)\s*\(([^)]*)\)\s*(?::\s*([^{;\n]+))?",
)
_ARROW_RE = re.compile(
    r"(?:^|\n)\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*(?::[^=\n]+)?=\s*(?:async\s*)?\(([^)]*)\)\s*(?::\s*([^=\n{]+))?\s*=>",
)
_FUNC_EXPR_RE = re.compile(
    r"(?:^|\n)\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?function\s*\(([^)]*)\)",
)
_METHOD_RE = re.compile(
    r"(?:^|\n)[ \t]+(?:(?:public|private|protected|static|readonly|async|override|abstract)\s+)*([A-Za-z_$][\w$]*)\s*(?:<[^>]*>)?\s*\(([^)]*)\)\s*(?::\s*([^{;\n]+))?\s*\{",
)
_ROUTE_RE = re.compile(
    r"""(?:^|[^\w.])(?:app|router|server)\.(get|post|put|delete|patch)\(\s*['"]([^'"]+)['"]""",
    re.MULTILINE,
)
_JSDOC_RE = re.compile(r"/\*\*([\s\S]*?)\*/\s*$")
_KEYWORDS = {"if", "for", "while", "switch", "catch", "function", "return", "new", "typeof", "constructor"}


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _doc_before(text: str, pos: int) -> str:
    before = text[:pos].rstrip()
    m = _JSDOC_RE.search(before)
    if not m:
        return ""
    lines = []
    for raw in m.group(1).splitlines():
        line = raw.strip().lstrip("*").strip()
        if not line:
            continue
        tag = re.match(r"@param\s+(?:\{[^}]*\}\s+)?([A-Za-z_$][\w$]*)\s*-?\s*(.*)", line)
        ret = re.match(r"@returns?\s+(?:\{[^}]*\}\s+)?(.*)", line)
        if tag:
            lines.append(f"@param {tag.group(1)}: {tag.group(2).strip()}")
        elif ret:
            lines.append(f"@returns: {ret.group(1).strip()}")
        elif not line.startswith("@"):
            lines.append(line)
    cleaned, _ = redact_text("\n".join(lines))
    return cleaned[:2000]


def _parse_params(raw: str) -> list[Parameter]:
    params: list[Parameter] = []
    raw = raw.strip()
    if not raw:
        return params
    depth = 0
    current = ""
    parts: list[str] = []
    for ch in raw:
        if ch in "<([{":
            depth += 1
        elif ch in ">)]}":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += ch
    if current.strip():
        parts.append(current)
    for part in parts:
        part = part.strip()
        if not part or part in {"self"}:
            continue
        part = part.lstrip(".")
        default = None
        if "=" in part:
            part, default = part.split("=", 1)
            default = default.strip()[:60]
        name, _, typ = part.partition(":")
        name = name.strip().split("?")[0].strip()
        if not re.match(r"^[A-Za-z_$][\w$]*$", name):
            continue
        params.append(Parameter(name=name, type=typ.strip()[:80] or None, default=default))
    return params


def _brace_end(text: str, start: int) -> int:
    """Return line number of the matching closing brace for the first '{' at/after start."""
    idx = text.find("{", start)
    if idx == -1:
        return _line_of(text, start)
    depth = 0
    in_str: str | None = None
    i = idx
    while i < len(text):
        ch = text[i]
        if in_str:
            if ch == "\\":
                i += 2
                continue
            if ch == in_str:
                in_str = None
        elif ch in "'\"`":
            in_str = ch
        elif ch == "/" and i + 1 < len(text) and text[i + 1] == "/":
            nl = text.find("\n", i)
            i = len(text) if nl == -1 else nl
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return _line_of(text, i)
        i += 1
    return _line_of(text, start)


def analyze_js(source: str, rel_path: str) -> ModuleInfo:
    ext = PurePosixPath(rel_path).suffix.lower()
    language = "TypeScript" if ext in {".ts", ".tsx"} else "JavaScript"
    p = PurePosixPath(rel_path)
    module = ModuleInfo(path=rel_path, module=p.stem, language=language)
    module.lines = source.count("\n") + (1 if source else 0)
    if "\x00" in source[:2000]:
        module.parse_status = "error"
        module.error = "Binary content detected"
        return module

    imports = sorted({m.group(1) for m in _IMPORT_RE.finditer(source) if not m.group(1).startswith(".")})
    relative = sorted({m.group(1) for m in _IMPORT_RE.finditer(source) if m.group(1).startswith(".")})
    module.imports = sorted(set(imports) | set(relative))
    if re.search(r"require\.main\s*===\s*module|app\.listen\(|import\.meta\.main", source):
        module.has_main = True
    for m in re.finditer(r"(?:process\.env\.([A-Z_][A-Z0-9_]*)|process\.env\[['\"]([A-Z_][A-Z0-9_]*)['\"]\])", source):
        name = m.group(1) or m.group(2)
        module.config_vars.append({"name": name, "file": rel_path, "line": _line_of(source, m.start())})

    for m in _ROUTE_RE.finditer(source):
        module.routes.append(
            Route(method=m.group(1).upper(), path=m.group(2)[:300], handler="(inline)",
                  file=rel_path, line=_line_of(source, m.start()), framework="express")
        )

    class_spans: list[tuple[int, int]] = []
    for m in _CLASS_RE.finditer(source):
        name = m.group(1)
        line = _line_of(source, m.start())
        end_line = _brace_end(source, m.end())
        doc = _doc_before(source, m.start())
        cleaned, redacted = redact_text(doc)
        module.symbols.append(Symbol(
            kind="class", name=name, qualname=name, module=module.module, file=rel_path,
            line=line, end_line=end_line, doc=cleaned, is_public=not name.startswith("_"),
            bases=[m.group(2)] if m.group(2) else [],
        ))
        module.redacted = module.redacted or redacted
        class_spans.append((m.end(), len(source)))

    for m in _FUNC_RE.finditer(source):
        name = m.group(1)
        if name in _KEYWORDS:
            continue
        module.symbols.append(Symbol(
            kind="function", name=name, qualname=name, module=module.module, file=rel_path,
            line=_line_of(source, m.start()), end_line=_brace_end(source, m.end()),
            doc=_doc_before(source, m.start()), is_public=not name.startswith("_"),
            is_async="async" in source[m.start():m.start(1)], params=_parse_params(m.group(2)),
            returns=m.group(3).strip() if m.group(3) else None,
        ))
    for regex in (_ARROW_RE, _FUNC_EXPR_RE):
        for m in regex.finditer(source):
            name = m.group(1)
            # Skip if it collides with a class method inside a class body.
            line = _line_of(source, m.start())
            module.symbols.append(Symbol(
                kind="function", name=name, qualname=name, module=module.module, file=rel_path,
                line=line, end_line=_brace_end(source, m.end()),
                doc=_doc_before(source, m.start()), is_public=not name.startswith("_"),
                params=_parse_params(m.group(2)),
                returns=(m.group(3).strip() if regex is _ARROW_RE and m.group(3) else None),
            ))

    # Methods inside each class span
    for cls_symbol, (start, end) in zip([s for s in module.symbols if s.kind == "class"], class_spans):
        body = source[start:end]
        # Limit to the class body lines before its closing brace.
        for m in _METHOD_RE.finditer(body):
            name = m.group(1)
            if name in _KEYWORDS:
                continue
            abs_pos = start + m.start()
            if _line_of(source, abs_pos) > cls_symbol.end_line:
                continue
            module.symbols.append(Symbol(
                kind="method", name=name, qualname=f"{cls_symbol.name}.{name}", module=module.module,
                file=rel_path, line=_line_of(source, abs_pos),
                end_line=_brace_end(source, abs_pos), doc=_doc_before(source, start + m.start() + 1),
                is_public=not name.startswith("_") and not name.startswith("#"),
                params=_parse_params(m.group(2)), returns=m.group(3).strip() if m.group(3) else None,
            ))
        # Remove duplicate function entries that are really class methods.
        inside = {s.qualname for s in module.symbols if s.kind == "method" and s.qualname.startswith(cls_symbol.name + ".")}
        module.symbols = [
            s for s in module.symbols
            if not (s.kind == "function" and s.name in inside and cls_symbol.line < s.line <= cls_symbol.end_line)
        ]

    if len(module.symbols) > 500:
        module.symbols = module.symbols[:500]
        module.parse_status = "partial"
        module.error = "Symbol limit reached; remaining symbols were skipped."
    return module
