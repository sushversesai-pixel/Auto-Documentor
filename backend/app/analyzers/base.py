"""Data model shared by all language analyzers."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Parameter:
    name: str
    type: str | None = None
    default: str | None = None


@dataclass
class Symbol:
    kind: str  # class | function | method
    name: str
    qualname: str
    module: str
    file: str
    line: int
    end_line: int = 0
    doc: str = ""
    summary: str = ""
    is_public: bool = True
    is_async: bool = False
    decorators: list[str] = field(default_factory=list)
    params: list[Parameter] = field(default_factory=list)
    returns: str | None = None
    bases: list[str] = field(default_factory=list)
    method_count: int = 0


@dataclass
class Route:
    method: str
    path: str
    handler: str
    file: str
    line: int
    framework: str


@dataclass
class ModuleInfo:
    path: str
    module: str
    language: str
    sha256: str = ""
    size: int = 0
    lines: int = 0
    imports: list[str] = field(default_factory=list)
    symbols: list[Symbol] = field(default_factory=list)
    routes: list[Route] = field(default_factory=list)
    config_vars: list[dict[str, Any]] = field(default_factory=list)
    has_main: bool = False
    doc: str = ""
    parse_status: str = "ok"  # ok | partial | error | unsupported
    error: str | None = None
    redacted: bool = False


def to_dict(value: Any) -> Any:
    if hasattr(value, "__dataclass_fields__"):
        return asdict(value)
    if isinstance(value, dict):
        return {k: to_dict(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_dict(v) for v in value]
    return value
