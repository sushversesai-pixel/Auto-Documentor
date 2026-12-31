"""Secret detection and redaction.

Source text is treated as untrusted. Before any docstring or excerpt is stored
or rendered, secret-looking values are replaced with a fixed marker. The raw
value is never persisted, logged or returned to the client.
"""
from __future__ import annotations

import re

REDACTED = "[REDACTED]"

_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    re.compile(r"(?i)(?:api[_-]?key|secret[_-]?key|access[_-]?token|auth[_-]?token|password|passwd|pwd)\s*[:=]\s*['\"]?([A-Za-z0-9_\-./+=]{8,})['\"]?"),
    re.compile(r"(?i)(?:bearer\s+)([A-Za-z0-9_\-.]{16,})"),
    re.compile(r"https?://[^\s:@/]+:([^\s@/]+)@"),
]

SENSITIVE_FILE_NAMES = {
    ".env", ".env.local", ".env.production", ".env.development",
    "id_rsa", "id_ed25519", "id_dsa", "credentials", "credentials.json",
    "secrets.json", "secrets.yaml", "secrets.yml", ".npmrc", ".pypirc",
    "netrc", ".netrc",
}
SENSITIVE_SUFFIXES = {".pem", ".key", ".p12", ".pfx", ".jks", ".keystore", ".kdbx"}
SENSITIVE_NAME_PREFIXES = (".env.", "id_rsa", "id_ed25519", "id_dsa", "service-account", "service_account")


def is_sensitive_path(rel_path: str) -> bool:
    """Return True when a file must never be analysed or exposed."""
    name = rel_path.replace("\\", "/").rstrip("/").split("/")[-1].lower()
    if name in SENSITIVE_FILE_NAMES:
        return True
    if any(name.startswith(p) for p in SENSITIVE_NAME_PREFIXES):
        return True
    return any(name.endswith(s) for s in SENSITIVE_SUFFIXES)


def redact_text(text: str) -> tuple[str, bool]:
    """Replace secret-looking values. Returns (clean_text, was_redacted)."""
    if not text:
        return text, False
    result = text
    for pattern in _PATTERNS:
        def _sub(match: re.Match[str]) -> str:
            whole = match.group(0)
            if match.lastindex:
                # Keep the key= part, redact only the value.
                value = match.group(1)
                return whole[: len(whole) - len(value)] + REDACTED
            return REDACTED

        result = pattern.sub(_sub, result)
    return result, result != text


def contains_secret(text: str) -> bool:
    _, changed = redact_text(text)
    return changed


def excerpt(text: str, start_line: int, end_line: int, max_chars: int = 1200) -> str:
    """Return a redacted excerpt of source lines, bounded in length."""
    lines = text.splitlines()
    chunk = "\n".join(lines[max(0, start_line - 1): max(0, end_line)])
    cleaned, _ = redact_text(chunk)
    if len(cleaned) > max_chars:
        cleaned = cleaned[:max_chars].rstrip() + "\n... (truncated)"
    return cleaned
