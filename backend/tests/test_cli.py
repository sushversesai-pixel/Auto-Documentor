"""CLI tests using Typer's CliRunner. Uses the same engine as the web app."""
import json
import zipfile
from pathlib import Path

from typer.testing import CliRunner

from cli.autodoc_cli import app as cli_app

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
runner = CliRunner()


def test_version():
    result = runner.invoke(cli_app, ["--version"])
    assert result.exit_code == 0
    assert "Auto Documenter 2.0.0" in result.output


def test_help():
    result = runner.invoke(cli_app, ["--help"])
    assert result.exit_code == 0
    for command in ["init", "analyze", "generate", "check", "serve", "build", "export"]:
        assert command in result.output


def test_analyze_json():
    result = runner.invoke(cli_app, ["analyze", str(EXAMPLES / "sample-python"), "--json"])
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["stats"]["symbols"] == 24
    assert data["stats"]["routes"] == 4
    assert data["languages"] == {"Python": 8}


def test_analyze_invalid_path_exit_code():
    result = runner.invoke(cli_app, ["analyze", "this-path-does-not-exist"])
    assert result.exit_code == 2


def test_init_creates_config_and_refuses_overwrite(tmp_path):
    result = runner.invoke(cli_app, ["init", str(tmp_path)])
    assert result.exit_code == 0
    config = tmp_path / "autodoc.yml"
    assert config.is_file() and "min_score" in config.read_text(encoding="utf-8")
    again = runner.invoke(cli_app, ["init", str(tmp_path)])
    assert again.exit_code == 1
    forced = runner.invoke(cli_app, ["init", str(tmp_path), "--force"])
    assert forced.exit_code == 0


def test_generate_with_config_and_incremental(tmp_path):
    out = tmp_path / "out"
    config = tmp_path / "autodoc.yml"
    config.write_text("output: out\nbuild_site: false\nmin_score: 50\n", encoding="utf-8")
    repo = tmp_path / "repo"
    import shutil
    shutil.copytree(EXAMPLES / "sample-python", repo)
    first = runner.invoke(cli_app, ["generate", str(repo), "--config", str(config), "--output", str(out), "--no-build"])
    assert first.exit_code == 0, first.output
    assert (out / "docs/index.md").is_file()
    assert (out / "docs/manifest.json").is_file()
    assert "Documentation health" in first.output

    # Second run without changes: nothing written, same content.
    index_before = (out / "docs/index.md").read_text(encoding="utf-8")
    second = runner.invoke(cli_app, ["generate", str(repo), "--config", str(config), "--output", str(out), "--no-build"])
    assert second.exit_code == 0, second.output
    assert (out / "docs/index.md").read_text(encoding="utf-8") == index_before

    # Modify a file: change summary appears.
    (repo / "app/config.py").write_text((repo / "app/config.py").read_text(encoding="utf-8") + "\n\ndef added():\n    \"\"\"Added.\"\"\"\n    return 1\n", encoding="utf-8")
    third = runner.invoke(cli_app, ["generate", str(repo), "--config", str(config), "--output", str(out), "--no-build"])
    assert third.exit_code == 0, third.output
    assert "1 modified files" in third.output or "modified" in third.output


def test_check_exit_codes(tmp_path):
    passed = runner.invoke(cli_app, ["check", str(EXAMPLES / "sample-python"), "--min-score", "10"])
    assert passed.exit_code == 0, passed.output
    failed = runner.invoke(cli_app, ["check", str(EXAMPLES / "sample-python"), "--min-score", "100"])
    assert failed.exit_code == 1
    json_result = runner.invoke(cli_app, ["check", str(EXAMPLES / "sample-python"), "--json"])
    assert json_result.exit_code == 0
    data = json.loads(json_result.output)
    assert data["score"] is not None and len(data["metrics"]) == 6
    assert "methodology" in data


def test_build_command(tmp_path):
    out = tmp_path / "site-out"
    result = runner.invoke(cli_app, ["build", str(EXAMPLES / "sample-javascript"), "--output", str(out)])
    assert result.exit_code == 0, result.output
    assert (out / "mkdocs.yml").is_file()
    assert (out / "site/index.html").is_file()


def test_export_markdown_and_diagrams(tmp_path):
    target = tmp_path / "docs.zip"
    result = runner.invoke(cli_app, ["export", str(EXAMPLES / "sample-java"), "--format", "markdown", "--output", str(target)])
    assert result.exit_code == 0, result.output
    with zipfile.ZipFile(target) as zf:
        assert "index.md" in zf.namelist()
    diagrams = tmp_path / "diagrams.zip"
    result = runner.invoke(cli_app, ["export", str(EXAMPLES / "sample-java"), "--format", "diagrams", "--output", str(diagrams)])
    assert result.exit_code == 0, result.output
    with zipfile.ZipFile(diagrams) as zf:
        names = zf.namelist()
        assert "diagrams/api-routes.mmd" in names
        assert "diagrams/class-inheritance.mmd" in names
    bad = runner.invoke(cli_app, ["export", str(EXAMPLES / "sample-java"), "--format", "pdf"])
    assert bad.exit_code == 2
