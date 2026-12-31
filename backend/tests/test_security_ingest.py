"""Security control tests: secret redaction, GitHub URL validation, ZIP extraction."""
import io
import stat
import zipfile

import pytest
from app.core.config import Limits
from app.security.secrets import contains_secret, is_sensitive_path, redact_text
from app.services.ingest import IngestError, clone_github, extract_zip, validate_github_url, validate_ref


def make_zip(entries: dict[str, bytes], symlink: str | None = None) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
        if symlink:
            info = zipfile.ZipInfo(symlink)
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            zf.writestr(info, "/etc/passwd")
    return buffer.getvalue()


class TestSecrets:
    def test_redacts_common_secret_formats(self):
        text = (
            "aws=AKIAIOSFODNN7EXAMPLE token=ghp_abcdefghijklmnopqrstuvwxyz0123456789 "
            "password = supersecretvalue123 key sk-abcdefghijklmnopqrstuvwxyz"
        )
        clean, changed = redact_text(text)
        assert changed
        assert "AKIAIOSFODNN7EXAMPLE" not in clean
        assert "ghp_abcdefghijklmnopqrstuvwxyz0123456789" not in clean
        assert "supersecretvalue123" not in clean
        assert "sk-abcdefghijklmnopqrstuvwxyz" not in clean
        assert "[REDACTED]" in clean

    def test_redacts_private_key_block(self):
        pem = "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEA1234\n-----END RSA PRIVATE KEY-----"
        clean, changed = redact_text(f"key:\n{pem}\n")
        assert changed and "MIIEowIBAAKCAQEA1234" not in clean

    def test_plain_text_is_unchanged(self):
        clean, changed = redact_text("This function returns a list of tasks.")
        assert not changed and clean == "This function returns a list of tasks."

    def test_sensitive_paths(self):
        for path in [".env", "config/.env.production", "keys/server.pem", "ssh/id_rsa", "secrets.json", ".npmrc"]:
            assert is_sensitive_path(path), path
        for path in ["src/main.py", "README.md", "package.json", "environment.py"]:
            assert not is_sensitive_path(path), path

    def test_contains_secret(self):
        assert contains_secret("token=ghp_abcdefghijklmnopqrstuvwxyz0123456789")
        assert not contains_secret("a normal sentence")


class TestGithubValidation:
    @pytest.mark.parametrize(
        "url,expected",
        [
            ("https://github.com/owner/repo", "https://github.com/owner/repo.git"),
            ("https://github.com/owner/repo.git", "https://github.com/owner/repo.git"),
            ("https://github.com/owner/repo/", "https://github.com/owner/repo.git"),
        ],
    )
    def test_accepts_public_github_urls(self, url, expected):
        clone_url, owner, repo = validate_github_url(url)
        assert clone_url == expected
        assert owner == "owner" and repo == "repo"

    @pytest.mark.parametrize(
        "url",
        [
            "http://github.com/owner/repo",
            "https://gitlab.com/owner/repo",
            "https://github.com.evil.example/owner/repo",
            "https://127.0.0.1/owner/repo",
            "https://localhost/owner/repo",
            "https://169.254.169.254/latest/meta-data",
            "https://user:pass@github.com/owner/repo",
            "https://github.com/owner/repo?token=abc",
            "https://github.com/owner",
            "https://github.com/owner/repo/extra",
            "https://github.com/../repo",
            "file:///etc/passwd",
            "",
            "not a url",
        ],
    )
    def test_rejects_unsafe_urls(self, url):
        with pytest.raises(IngestError):
            validate_github_url(url)

    def test_clone_rejects_oversized_repository_before_download(self, monkeypatch, tmp_path):
        monkeypatch.setattr("app.services.ingest.github_repo_size_kb", lambda owner, repo: 10 * 1024 * 1024)
        monkeypatch.setenv("AUTODOC_MAX_REPO_MB", "1")
        with pytest.raises(IngestError) as exc:
            clone_github("https://github.com/owner/repo", None, tmp_path / "dest")
        assert exc.value.status_code == 413
        assert not (tmp_path / "dest").exists()

    def test_ref_validation(self):
        assert validate_ref("main") == "main"
        assert validate_ref("feature/new-ui") == "feature/new-ui"
        assert validate_ref(None) is None
        for bad in ["../main", "main..x", "--upload-pack=evil", "main branch", "a" * 200, "/main"]:
            with pytest.raises(IngestError):
                validate_ref(bad)


class TestZipExtraction:
    def test_extracts_safe_archive(self, tmp_path):
        data = make_zip({"project/README.md": b"# Hi", "project/src/app.py": b"print('x')\n"})
        stats = extract_zip(data, tmp_path / "out")
        assert stats["files"] == 2
        assert (tmp_path / "out/project/src/app.py").read_text() == "print('x')\n"

    @pytest.mark.parametrize("name", ["../evil.txt", "a/../../evil.txt", "/etc/passwd", "C:/Windows/evil.txt", "..\\evil.txt"])
    def test_rejects_traversal_and_absolute_paths(self, tmp_path, name):
        data = make_zip({name: b"evil"})
        with pytest.raises(IngestError):
            extract_zip(data, tmp_path / "out")
        assert not (tmp_path / "evil.txt").exists()

    def test_rejects_symlink_entries(self, tmp_path):
        data = make_zip({"ok.txt": b"ok"}, symlink="link")
        with pytest.raises(IngestError, match="symbolic link"):
            extract_zip(data, tmp_path / "out")

    def test_rejects_invalid_and_empty_archives(self, tmp_path):
        with pytest.raises(IngestError):
            extract_zip(b"not a zip", tmp_path / "out")
        with pytest.raises(IngestError):
            extract_zip(b"", tmp_path / "out")

    def test_rejects_too_many_files(self, tmp_path):
        data = make_zip({f"f{i}.txt": b"x" for i in range(6)})
        with pytest.raises(IngestError):
            extract_zip(data, tmp_path / "out", Limits(max_zip_files=5))

    def test_rejects_zip_bomb_declared_size(self, tmp_path):
        data = make_zip({"big.txt": b"0" * 5000})
        with pytest.raises(IngestError):
            extract_zip(data, tmp_path / "out", Limits(max_zip_uncompressed_bytes=1000))

    def test_rejects_compressed_size_limit(self, tmp_path):
        data = make_zip({"a.txt": b"hello"})
        with pytest.raises(IngestError):
            extract_zip(data, tmp_path / "out", Limits(max_zip_compressed_bytes=5))

    def test_skips_large_files_and_rejects_encrypted(self, tmp_path):
        data = make_zip({"small.txt": b"ok", "big.txt": b"x" * 500})
        stats = extract_zip(data, tmp_path / "out", Limits(max_file_bytes=100))
        assert stats["files"] == 1
        assert stats["skipped_large_files"] == 1

        from app.services.ingest import _validate_zip_member

        info = zipfile.ZipInfo("secret.txt")
        info.flag_bits = 0x1
        with pytest.raises(IngestError, match="Encrypted"):
            _validate_zip_member(info, Limits())

    def test_extracted_permissions_are_not_trusted(self, tmp_path):
        data = make_zip({"run.sh": b"#!/bin/sh\n"})
        extract_zip(data, tmp_path / "out")
        mode = (tmp_path / "out/run.sh").stat().st_mode
        assert not mode & stat.S_IXUSR
