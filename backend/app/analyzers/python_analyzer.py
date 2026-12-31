"""Python analyzer based on the standard ``ast`` module.

The analyzed code is parsed only. It is never imported or executed.
"""
from __future__ import annotations

import ast
from pathlib import PurePosixPath

from ..security.secrets import redact_text
from .base import ModuleInfo, Parameter, Route, Symbol

_ROUTE_METHODS = {"get", "post", "put", "delete", "patch", "options", "head", "route", "websocket"}


def _unparse(node: ast.AST | None) -> str | None:
    if node is None:
        return None
    try:
        text = ast.unparse(node)
    except Exception:
        return None
    return text if len(text) <= 200 else text[:200] + "..."


def _module_name(rel_path: str) -> str:
    p = PurePosixPath(rel_path)
    parts = list(p.with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts) if parts else p.stem


def _params(args: ast.arguments, skip_first: bool) -> list[Parameter]:
    out: list[Parameter] = []
    positional = list(args.posonlyargs) + list(args.args)
    if skip_first and positional:
        positional = positional[1:]
    defaults = list(args.defaults)
    all_args = list(args.posonlyargs) + list(args.args)
    default_map: dict[int, str] = {}
    for i, d in enumerate(defaults):
        idx = len(all_args) - len(defaults) + i
        default_map[idx] = _unparse(d) or ""
    for i, a in enumerate(all_args):
        if skip_first and i == 0:
            continue
        out.append(Parameter(name=a.arg, type=_unparse(a.annotation), default=default_map.get(i)))
    for a in args.kwonlyargs:
        out.append(Parameter(name=a.arg, type=_unparse(a.annotation), default=""))
    if args.vararg:
        out.append(Parameter(name="*" + args.vararg.arg, type=_unparse(args.vararg.annotation)))
    if args.kwarg:
        out.append(Parameter(name="**" + args.kwarg.arg, type=_unparse(args.kwarg.annotation)))
    return out


def _clean_doc(doc: str | None) -> tuple[str, bool]:
    if not doc:
        return "", False
    cleaned = doc.strip()
    cleaned, redacted = redact_text(cleaned)
    if len(cleaned) > 4000:
        cleaned = cleaned[:4000].rstrip() + "\n..."
    return cleaned, redacted


def analyze_python(source: str, rel_path: str) -> ModuleInfo:
    module = ModuleInfo(path=rel_path, module=_module_name(rel_path), language="Python")
    module.lines = source.count("\n") + (1 if source and not source.endswith("\n") else 0)
    try:
        tree = ast.parse(source, filename=rel_path)
    except SyntaxError as exc:
        module.parse_status = "error"
        module.error = f"SyntaxError at line {exc.lineno}: {exc.msg}"
        return module

    doc, redacted = _clean_doc(ast.get_docstring(tree))
    module.doc = doc
    module.redacted = redacted

    imports: list[str] = []
    packages: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                prefix = "." * (node.level or 0)
                imports.append(prefix + node.module)
        elif isinstance(node, ast.Call):
            name = _call_name(node)
            if name in {"os.getenv", "os.environ.get"} and node.args:
                var = node.args[0]
                if isinstance(var, ast.Constant) and isinstance(var.value, str):
                    module.config_vars.append({"name": var.value, "file": rel_path, "line": node.lineno})
            elif name == "os.environ" and node.args and isinstance(node.args[0], ast.Constant):
                pass
        elif isinstance(node, ast.Subscript):
            if isinstance(node.value, ast.Attribute) and node.value.attr == "environ":
                if isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str):
                    module.config_vars.append({"name": node.slice.value, "file": rel_path, "line": node.lineno})
    for imp in imports:
        top = imp.lstrip(".").split(".")[0]
        if top:
            packages.add(top)
    module.imports = sorted({i for i in imports})

    framework = _detect_python_framework(module.imports)

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            module.symbols.append(_make_function(node, rel_path, module.module, framework, module, None))
        elif isinstance(node, ast.ClassDef):
            cdoc, cred = _clean_doc(ast.get_docstring(node))
            module.redacted = module.redacted or cred
            cls = Symbol(
                kind="class",
                name=node.name,
                qualname=node.name,
                module=module.module,
                file=rel_path,
                line=node.lineno,
                end_line=getattr(node, "end_lineno", node.lineno) or node.lineno,
                doc=cdoc,
                is_public=not node.name.startswith("_"),
                decorators=[_unparse(d) or "" for d in node.decorator_list],
                bases=[_unparse(b) or "" for b in node.bases],
            )
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    cls.method_count += 1
                    module.symbols.append(
                        _make_function(child, rel_path, module.module, framework, module, node.name)
                    )
            module.symbols.append(cls)
        elif isinstance(node, ast.If):
            test = node.test
            if (
                isinstance(test, ast.Compare)
                and isinstance(test.left, ast.Name)
                and test.left.id == "__name__"
            ):
                module.has_main = True
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    module.symbols.append(_make_function(child, rel_path, module.module, framework, module, None))
                elif isinstance(child, ast.ClassDef):
                    pass
        if len(module.symbols) > 500:
            module.parse_status = "partial"
            module.error = "Symbol limit reached; remaining symbols were skipped."
            break

    return module


def _call_name(node: ast.Call) -> str:
    func = node.func
    parts: list[str] = []
    while isinstance(func, ast.Attribute):
        parts.append(func.attr)
        func = func.value
    if isinstance(func, ast.Name):
        parts.append(func.id)
    return ".".join(reversed(parts))


def _detect_python_framework(imports: list[str]) -> str:
    joined = " ".join(imports).lower()
    if "fastapi" in joined:
        return "fastapi"
    if "flask" in joined:
        return "flask"
    return "web"


def _make_function(node, rel_path, module_name, framework, module, class_name):
    doc, redacted = _clean_doc(ast.get_docstring(node))
    module.redacted = module.redacted or redacted
    name = node.name
    qualname = f"{class_name}.{name}" if class_name else name
    is_private = name.startswith("_") and not (name.startswith("__") and name.endswith("__"))
    if name.startswith("__") and name.endswith("__"):
        is_public = False
    else:
        is_public = not is_private
    sym = Symbol(
        kind="method" if class_name else "function",
        name=name,
        qualname=qualname,
        module=module_name,
        file=rel_path,
        line=node.lineno,
        end_line=getattr(node, "end_lineno", node.lineno) or node.lineno,
        doc=doc,
        is_public=is_public,
        is_async=isinstance(node, ast.AsyncFunctionDef),
        decorators=[_unparse(d) or "" for d in node.decorator_list],
        params=_params(node.args, skip_first=bool(class_name and not _is_static(node))),
        returns=_unparse(node.returns),
    )
    # Framework route decorators
    for dec in node.decorator_list:
        if not isinstance(dec, ast.Call) or not isinstance(dec.func, ast.Attribute):
            continue
        method_name = dec.func.attr.lower()
        if method_name not in _ROUTE_METHODS:
            continue
        if not dec.args or not isinstance(dec.args[0], ast.Constant) or not isinstance(dec.args[0].value, str):
            continue
        path = dec.args[0].value[:300]
        http_method = method_name.upper()
        if method_name in {"route", "api_route"}:
            http_method = "GET"
            for kw in dec.keywords:
                if kw.arg == "methods" and isinstance(kw.value, (ast.List, ast.Tuple, ast.Set)):
                    vals = [e.value for e in kw.value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
                    if vals:
                        http_method = ",".join(v.upper() for v in vals)
        elif method_name == "websocket":
            http_method = "WS"
        fw = framework
        if method_name == "route":
            fw = "flask"
        module.routes.append(
            Route(method=http_method, path=path, handler=qualname, file=rel_path, line=node.lineno, framework=fw)
        )
    return sym


def _is_static(node) -> bool:
    for d in node.decorator_list:
        if isinstance(d, ast.Name) and d.id == "staticmethod":
            return True
    return False
