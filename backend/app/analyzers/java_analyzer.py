"""Java analyzer using line-based regular expressions.

It extracts classes, inheritance, methods, imports and Spring route annotations.
It is a static, best-effort analyzer and never compiles or runs Java code.
"""
from __future__ import annotations

import re
from pathlib import PurePosixPath

from ..security.secrets import redact_text
from .base import ModuleInfo, Parameter, Route, Symbol

_PACKAGE_RE = re.compile(r"^\s*package\s+([\w.]+)\s*;", re.MULTILINE)
_IMPORT_RE = re.compile(r"^\s*import\s+(?:static\s+)?([\w.*]+)\s*;", re.MULTILINE)
_CLASS_RE = re.compile(
    r"(?:^|\n)[ \t]*(?:(?:public|private|protected|static|abstract|final)\s+)*(?:class|interface|enum|record)\s+([A-Za-z_]\w*)"
    r"(?:\s+extends\s+([\w.<>]+))?(?:\s+implements\s+([\w.,<>\s]+))?"
)
_METHOD_RE = re.compile(
    r"(?:^|\n)[ \t]*(?:(?:public|private|protected|static|final|synchronized|abstract|native|default)\s+)+"
    r"(?:<[^>]+>\s+)?([\w.<>\[\]]+)\s+([A-Za-z_]\w*)\s*\(([^)]*)\)\s*(?:throws\s+[\w.,\s]+)?\{"
)
_ROUTE_RE = re.compile(r"@(Get|Post|Put|Delete|Patch)Mapping\(\s*(?:value\s*=\s*)?[\"']([^\"']+)[\"']")
_MAPPING_RE = re.compile(r"@RequestMapping\(\s*(?:value\s*=\s*)?[\"']([^\"']+)[\"']")
_KEYWORDS = {"if", "for", "while", "switch", "catch", "return", "new", "synchronized"}


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _brace_end(text: str, start: int) -> int:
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
        elif ch in "'\"":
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


def _doc_before(text: str, pos: int) -> str:
    before = text[:pos].rstrip()
    if not before.endswith("*/"):
        return ""
    start = before.rfind("/**")
    if start == -1:
        return ""
    raw = before[start + 3:-2]
    lines = []
    for line in raw.splitlines():
        line = line.strip().lstrip("*").strip()
        if not line:
            continue
        if line.startswith(("@param", "@return")):
            lines.append(line)
        elif not line.startswith("@"):
            lines.append(line)
    cleaned, _ = redact_text("\n".join(lines))
    return cleaned[:2000]


def _parse_params(raw: str) -> list[Parameter]:
    params: list[Parameter] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        part = re.sub(r"@\w+(?:\([^)]*\))?\s*", "", part).strip()
        m = re.match(r"(?:final\s+)?([\w.<>\[\],\s]+?)\s+([A-Za-z_]\w*)$", part)
        if m:
            params.append(Parameter(name=m.group(2), type=m.group(1).strip()))
    return params


def analyze_java(source: str, rel_path: str) -> ModuleInfo:
    p = PurePosixPath(rel_path)
    pkg_m = _PACKAGE_RE.search(source)
    module_name = (pkg_m.group(1) + "." if pkg_m else "") + p.stem
    module = ModuleInfo(path=rel_path, module=module_name, language="Java")
    module.lines = source.count("\n") + (1 if source else 0)
    module.imports = sorted(set(_IMPORT_RE.findall(source)))

    classes: list[tuple[Symbol, int, int]] = []
    for m in _CLASS_RE.finditer(source):
        name = m.group(1)
        line = _line_of(source, m.start())
        end_line = _brace_end(source, m.end())
        bases = []
        if m.group(2):
            bases.append(m.group(2).strip().split("<")[0].split(".")[-1])
        if m.group(3):
            bases.extend(b.strip().split("<")[0].split(".")[-1] for b in m.group(3).split(",") if b.strip())
        doc = _doc_before(source, m.start())
        cleaned, redacted = redact_text(doc)
        module.redacted = module.redacted or redacted
        sym = Symbol(
            kind="class", name=name, qualname=name, module=module.module, file=rel_path,
            line=line, end_line=end_line, doc=cleaned, is_public=not name.startswith("_"),
            bases=bases,
        )
        module.symbols.append(sym)
        classes.append((sym, m.end(), len(source)))

    for cls_sym, start, _end in classes:
        body = source[start:]
        for m in _METHOD_RE.finditer(body):
            name = m.group(2)
            if name in _KEYWORDS or name == cls_sym.name:
                continue
            line = _line_of(source, start + m.start())
            if line > cls_sym.end_line:
                continue
            mdoc, mred = redact_text(_doc_before(source, start + m.start() + 1))
            module.redacted = module.redacted or mred
            module.symbols.append(Symbol(
                kind="method", name=name, qualname=f"{cls_sym.name}.{name}", module=module.module,
                file=rel_path, line=line, end_line=_brace_end(source, start + m.end()),
                doc=mdoc,
                params=_parse_params(m.group(3)), returns=m.group(1).strip(),
                is_public="public" in source[start + m.start(): start + m.start(2)],
            ))
            cls_sym.method_count += 1
        # Routes annotated on methods
        for m in _ROUTE_RE.finditer(body):
            line = _line_of(source, start + m.start())
            if line > cls_sym.end_line:
                continue
            module.routes.append(Route(
                method=m.group(1).upper(), path=m.group(2)[:300], handler=cls_sym.name,
                file=rel_path, line=line, framework="spring",
            ))
        for m in _MAPPING_RE.finditer(body):
            line = _line_of(source, start + m.start())
            if line > cls_sym.end_line:
                continue
            module.routes.append(Route(
                method="ANY", path=m.group(1)[:300], handler=cls_sym.name,
                file=rel_path, line=line, framework="spring",
            ))

    if len(module.symbols) > 500:
        module.symbols = module.symbols[:500]
        module.parse_status = "partial"
        module.error = "Symbol limit reached; remaining symbols were skipped."
    return module


def looks_like_java(source: str) -> bool:
    return bool(re.search(r"\b(class|interface|enum|record)\s+\w+", source) and ";" in source)
