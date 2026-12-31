"""Safe repository ingestion: GitHub clones and ZIP archives.

Controls:
- GitHub only, HTTPS only, strict owner/repo/ref validation (no SSRF).
- Git runs with an argument array, hooks disabled, no submodules, no prompts.
- ZIP entries are validated (no traversal, no absolute paths, no symlinks,
  no encryption) and extracted manually with size and file-count limits.
- Imported code is never executed.
"""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import stat
import subprocess
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import urlparse

from ..core.config import (
    ALLOWED_GITHUB_HOSTS,
    GITHUB_NAME_RE,
    GITHUB_REF_RE,
    Limits,
    max_github_repo_kb,
)
from ..core.config import limits as get_limits


class IngestError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def validate_github_url(url: str) -> tuple[str, str, str]:
    """Return (canonical_clone_url, owner, repo) or raise IngestError."""
    if not url or not isinstance(url, str) or len(url) > 500:
        raise IngestError("A GitHub repository URL is required.")
    url = url.strip()
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_GITHUB_HOSTS:
        raise IngestError("Only public GitHub URLs over HTTPS are accepted (https://github.com/owner/repo).")
    if parsed.username or parsed.password or parsed.port:
        raise IngestError("The repository URL must not contain credentials or a port.")
    if parsed.query or parsed.fragment:
        raise IngestError("The repository URL must not contain a query string or fragment.")
    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) != 2:
        raise IngestError("The repository URL must have the form https://github.com/owner/repo.")
    owner, repo = parts
    if repo.endswith(".git"):
        repo = repo[:-4]
    if not re.match(GITHUB_NAME_RE, owner) or not re.match(GITHUB_NAME_RE, repo) or owner in {".", ".."} or repo in {".", ".."}:
        raise IngestError("The repository owner or name contains unsupported characters.")
    return f"https://github.com/{owner}/{repo}.git", owner, repo


def validate_ref(ref: str | None) -> str | None:
    if ref is None or ref == "":
        return None
    ref = ref.strip()
    if not re.match(GITHUB_REF_RE, ref) or ".." in ref or ref.startswith("/") or ref.endswith("/") or ref.endswith(".lock"):
        raise IngestError("The branch or commit reference is not valid.")
    return ref


def github_repo_size_kb(owner: str, repo: str, timeout: float = 5.0) -> int | None:
    """Best-effort repository size in KB from the public GitHub API.

    Returns None when the lookup fails (rate limit, network error), so the
    post-download size limits still apply as the fallback control.
    """
    request = urllib.request.Request(
        f"https://api.github.com/repos/{owner}/{repo}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "auto-documenter"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # nosec B310 - fixed HTTPS host
            payload = json.loads(response.read(65536).decode("utf-8", errors="replace"))
    except Exception:
        return None
    size = payload.get("size") if isinstance(payload, dict) else None
    return int(size) if isinstance(size, (int, float)) else None


def clone_github(url: str, ref: str | None, dest: Path, lim: Limits | None = None) -> tuple[str, str, str]:
    """Shallow-clone a validated public GitHub repository. Returns (clone_url, owner, repo)."""
    lim = lim or get_limits()
    clone_url, owner, repo = validate_github_url(url)
    ref = validate_ref(ref)
    # Reject clearly oversized repositories before downloading them. Without this,
    # an anonymous visitor could pull gigabytes into the small demo instance.
    max_kb = max_github_repo_kb()
    size_kb = github_repo_size_kb(owner, repo)
    if size_kb is not None and size_kb > max_kb:
        raise IngestError(
            f"Repository is too large for analysis (limit {max_kb // 1024} MB). Try a smaller repository.",
            413,
        )
    if dest.exists():
        shutil.rmtree(dest, ignore_errors=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "git", "-c", "core.hooksPath=", "-c", "core.fsmonitor=false", "-c", "protocol.ext.allow=never",
        "clone", "--depth", "1", "--no-tags", "--single-branch", "--no-recurse-submodules",
    ]
    if ref:
        cmd += ["--branch", ref]
    cmd += [clone_url, str(dest)]
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": os.environ.get("HOME", str(dest.parent)),
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_ASKPASS": "echo",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_LFS_SKIP_SMUDGE": "1",
        "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
    }
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120, env=env, shell=False)
    except FileNotFoundError as exc:
        raise IngestError("Git is not installed on the server.", 500) from exc
    except subprocess.TimeoutExpired as exc:
        shutil.rmtree(dest, ignore_errors=True)
        raise IngestError("Repository download timed out.", 408) from exc
    if result.returncode != 0:
        shutil.rmtree(dest, ignore_errors=True)
        stderr = (result.stderr or "").lower()
        if "not found" in stderr or "repository not found" in stderr or "could not read from remote" in stderr or "authentication failed" in stderr:
            raise IngestError("Repository not found. Only public repositories can be imported.", 404)
        if "remote branch" in stderr and "not found" in stderr:
            raise IngestError("The requested branch or reference does not exist.", 404)
        raise IngestError("Could not clone the repository. Check that it is public and the reference is valid.", 400)

    revision = None
    try:
        rev = subprocess.run(
            ["git", "-C", str(dest), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=15, env=env, shell=False,
        )
        if rev.returncode == 0:
            revision = rev.stdout.strip()[:64]
    except Exception:
        revision = None
    # Remove Git metadata so no hooks or config from the repository remain.
    if revision:
        try:
            (dest / ".autodoc-revision").write_text(revision, encoding="utf-8")
        except OSError:
            pass
    git_dir = dest / ".git"
    if git_dir.exists():
        shutil.rmtree(git_dir, ignore_errors=True)
    # Enforce repository limits after download.
    total = 0
    count = 0
    for root, dirs, files in os.walk(dest, followlinks=False):
        dirs[:] = [d for d in dirs if not (Path(root) / d).is_symlink()]
        for f in files:
            p = Path(root) / f
            if p.is_symlink():
                continue
            count += 1
            try:
                total += p.stat().st_size
            except OSError:
                pass
            if count > lim.max_files * 4 or total > lim.max_total_bytes * 2:
                shutil.rmtree(dest, ignore_errors=True)
                raise IngestError("Repository exceeds the size limit for analysis.", 413)
    return clone_url, owner, repo


def _validate_zip_member(info: zipfile.ZipInfo, lim: Limits) -> str:
    raw = info.filename
    if not raw:
        raise IngestError("The archive contains an entry with an empty name.")
    if "\x00" in raw:
        raise IngestError("The archive contains an unsafe file name.")
    name = raw.replace("\\", "/")
    if name.startswith("/") or re.match(r"^[A-Za-z]:", name):
        raise IngestError("The archive contains an absolute path.")
    parts = name.split("/")
    if any(part == ".." for part in parts):
        raise IngestError("The archive contains a path traversal entry.")
    mode = (info.external_attr >> 16) & 0o170000
    if mode == stat.S_IFLNK:
        raise IngestError("The archive contains a symbolic link.")
    if info.flag_bits & 0x1:
        raise IngestError("Encrypted archives are not supported.")
    if info.file_size > lim.max_file_bytes and not info.is_dir():
        # Large files are skipped instead of rejecting the whole archive.
        pass
    return name.rstrip("/")


def extract_zip(data: bytes, dest: Path, lim: Limits | None = None) -> dict:
    """Safely extract a ZIP archive into ``dest``. Returns extraction statistics."""
    lim = lim or get_limits()
    if len(data) == 0:
        raise IngestError("The uploaded file is empty.")
    if len(data) > lim.max_zip_compressed_bytes:
        raise IngestError(f"The archive exceeds the compressed size limit ({lim.max_zip_compressed_bytes // (1024 * 1024)} MB).", 413)
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise IngestError("The uploaded file is not a valid ZIP archive.") from exc
    dest.mkdir(parents=True, exist_ok=True)
    dest_resolved = dest.resolve()
    files = 0
    total = 0
    skipped_large = 0
    with zf:
        infos = zf.infolist()
        if len(infos) > lim.max_zip_files:
            raise IngestError(f"The archive contains too many entries (limit {lim.max_zip_files}).", 413)
        declared_total = sum(max(0, i.file_size) for i in infos if not i.is_dir())
        if declared_total > lim.max_zip_uncompressed_bytes:
            raise IngestError("The archive would expand beyond the size limit.", 413)
        validated: list[tuple[zipfile.ZipInfo, str]] = []
        for info in infos:
            name = _validate_zip_member(info, lim)
            if not name:
                continue
            target = (dest / name).resolve()
            try:
                target.relative_to(dest_resolved)
            except ValueError as exc:
                raise IngestError("The archive contains a path traversal entry.") from exc
            validated.append((info, name))
        for info, name in validated:
            target = dest / name
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            if info.file_size > lim.max_file_bytes:
                skipped_large += 1
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            # Ensure the parent is still inside the destination (no symlink trickery).
            try:
                target.parent.resolve().relative_to(dest_resolved)
            except ValueError as exc:
                raise IngestError("The archive contains an unsafe path.") from exc
            written = 0
            with zf.open(info) as src, target.open("wb") as out:
                while True:
                    chunk = src.read(65536)
                    if not chunk:
                        break
                    written += len(chunk)
                    total += len(chunk)
                    if written > lim.max_file_bytes:
                        raise IngestError("An archive entry exceeds the uncompressed file size limit.", 413)
                    if total > lim.max_zip_uncompressed_bytes:
                        raise IngestError("The archive exceeds the uncompressed size limit.", 413)
                    out.write(chunk)
            # Do not trust permissions from the archive.
            try:
                os.chmod(target, 0o644)
            except OSError:
                pass
            files += 1
    if files == 0:
        raise IngestError("The archive contains no files to analyze.")
    return {"files": files, "uncompressed_bytes": total, "skipped_large_files": skipped_large}
