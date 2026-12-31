"""Helper script for end-to-end tests (zip creation and export verification)."""
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def make_unsafe_zip(target: str) -> None:
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("../evil.txt", b"escaped")
        zf.writestr("safe.py", b"def ok():\n    pass\n")


def make_bad_zip(target: str) -> None:
    Path(target).write_bytes(b"this is not a zip file")


def verify_export(markdown_zip: str, mkdocs_config: str, workdir: str) -> None:
    """Extract the exported Markdown, add the exported MkDocs config, build with strict mode."""
    work = Path(workdir)
    work.mkdir(parents=True, exist_ok=True)
    docs = work / "docs"
    docs.mkdir(exist_ok=True)
    with zipfile.ZipFile(markdown_zip) as zf:
        names = zf.namelist()
        assert "index.md" in names, names
        for name in names:
            if name.endswith("/") or ".." in name.split("/") or name.startswith("/"):
                continue
            target = docs / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zf.read(name))
    (work / "mkdocs.yml").write_text(Path(mkdocs_config).read_text(encoding="utf-8"), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "mkdocs", "build", "--strict", "-f", str(work / "mkdocs.yml")],
        cwd=str(work), capture_output=True, text=True, timeout=240,
    )
    if result.returncode != 0:
        print(result.stdout[-2000:])
        print(result.stderr[-2000:])
        raise SystemExit(1)
    index = work / "site" / "index.html"
    if not index.is_file():
        raise SystemExit("index.html missing")
    print("BUILD_OK", index)


if __name__ == "__main__":
    command = sys.argv[1]
    if command == "unsafe-zip":
        make_unsafe_zip(sys.argv[2])
    elif command == "bad-zip":
        make_bad_zip(sys.argv[2])
    elif command == "verify-export":
        verify_export(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        raise SystemExit(f"unknown command {command}")
