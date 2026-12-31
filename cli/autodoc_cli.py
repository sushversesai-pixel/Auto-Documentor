"""Auto Documenter CLI. Uses the same engine as the web application."""
from __future__ import annotations

import json
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Optional

# Make the backend engine importable when running from a checkout.
_BACKEND = Path(__file__).resolve().parents[1] / "backend"
if _BACKEND.is_dir() and str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

import typer  # noqa: E402
import yaml  # noqa: E402
from app.core.config import VERSION  # noqa: E402
from app.generators.markdown import generate_docs  # noqa: E402
from app.services.analyzer import analyze_repository  # noqa: E402
from app.services.mkdocs_builder import build_site, write_mkdocs_config  # noqa: E402

app = typer.Typer(add_completion=False, help="Auto Documenter: from source code to living documentation.")
CONFIG_FILE = "autodoc.yml"
DEFAULT_CONFIG = {
    "output": "autodoc-docs",
    "exclude": [],
    "min_score": 70,
    "theme": "light",
    "accent": "teal",
    "build_site": True,
    "max_diagram_nodes": 25,
    "use_ai": False,
    "ai_consent": False,
}


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"Auto Documenter {VERSION}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(False, "--version", callback=_version_callback, is_eager=True, help="Show the version and exit."),
) -> None:
    """Auto Documenter command line tool."""


def _load_config(path: Optional[Path], target: Path) -> dict:
    cfg = dict(DEFAULT_CONFIG)
    candidates = []
    if path:
        candidates.append(Path(path))
    else:
        candidates.append(target / CONFIG_FILE if target.is_dir() else target.parent / CONFIG_FILE)
        candidates.append(Path.cwd() / CONFIG_FILE)
    for candidate in candidates:
        if candidate.is_file():
            try:
                data = yaml.safe_load(candidate.read_text(encoding="utf-8")) or {}
            except Exception as exc:
                typer.echo(f"Error: could not read configuration file {candidate}: {exc}", err=True)
                raise typer.Exit(code=2)
            if isinstance(data, dict):
                cfg.update({k: v for k, v in data.items() if k in DEFAULT_CONFIG})
            break
    return cfg


def _fail(message: str, code: int = 2) -> None:
    typer.echo(f"Error: {message}", err=True)
    raise typer.Exit(code=code)


def _analyze(target: Path, cfg: dict):
    if not target.exists() or not target.is_dir():
        _fail(f"Path '{target}' is not a directory.")
    excludes = cfg.get("exclude") or []
    if not isinstance(excludes, list):
        excludes = []
    return analyze_repository(target.resolve(), target.resolve().name, extra_excludes={str(e) for e in excludes})


def _generate(target: Path, output: Path, cfg: dict, overwrite: bool = False) -> dict:
    analysis = _analyze(target, cfg)
    analysis_dict = analysis.to_dict()
    docs = output / "docs"
    manifest_file = docs / "manifest.json"
    previous = None
    if manifest_file.is_file():
        try:
            previous = json.loads(manifest_file.read_text(encoding="utf-8"))
        except Exception:
            previous = None
    result = generate_docs(
        analysis_dict, docs, previous_manifest=previous, overwrite=overwrite,
        max_diagram_nodes=int(cfg.get("max_diagram_nodes", 25)),
        settings={"theme": cfg.get("theme", "light"), "accent": cfg.get("accent", "teal")},
    )
    diagrams_dir = output / "diagrams"
    diagrams_dir.mkdir(parents=True, exist_ok=True)
    for old in diagrams_dir.glob("*.mmd"):
        old.unlink()
    for name, source in result["diagrams"].items():
        (diagrams_dir / f"{name}.mmd").write_text(source + "\n", encoding="utf-8")
    if cfg.get("build_site", True):
        result["build"] = build_site(
            output, docs, analysis.name, sorted(result["pages"].keys()),
            theme=cfg.get("theme", "light"), accent=cfg.get("accent", "teal"),
        )
    else:
        result["build"] = {"status": "skipped"}
    result["analysis"] = analysis_dict
    return result


@app.command()
def init(
    path: Path = typer.Argument(Path("."), help="Directory where autodoc.yml is created."),
    force: bool = typer.Option(False, "--force", help="Overwrite an existing autodoc.yml."),
) -> None:
    """Create a default autodoc.yml configuration file."""
    directory = path if path.is_dir() else path.parent
    config_path = directory / CONFIG_FILE
    if config_path.exists() and not force:
        _fail(f"{config_path} already exists. Use --force to overwrite it.", 1)
    config_path.write_text(yaml.safe_dump(DEFAULT_CONFIG, sort_keys=False), encoding="utf-8")
    typer.echo(f"Created {config_path}")


@app.command()
def analyze(
    path: Path = typer.Argument(Path("."), help="Repository directory to analyze."),
    config: Optional[Path] = typer.Option(None, "--config", "-c", help="Path to autodoc.yml."),
    as_json: bool = typer.Option(False, "--json", help="Print the result as JSON."),
) -> None:
    """Analyze a repository and print extracted facts."""
    cfg = _load_config(config, path)
    analysis = _analyze(path, cfg)
    data = analysis.to_dict()
    if as_json:
        typer.echo(json.dumps({
            "name": data["name"], "stats": data["stats"], "languages": data["languages"],
            "dependencies": data["dependencies"], "routes": data["routes"], "warnings": data["warnings"],
            "config_vars": data["config_vars"], "files": data["files"],
        }, indent=2))
        return
    s = data["stats"]
    typer.echo(f"Project: {data['name']}")
    typer.echo(f"Files: {s['total_files']} discovered, {s['analyzed_files']} analyzed")
    typer.echo(f"Languages: {', '.join(f'{k} ({v})' for k, v in sorted(data['languages'].items())) or 'none'}")
    typer.echo(f"Symbols: {s['symbols']} ({s['classes']} classes, {s['functions']} functions, {s['methods']} methods)")
    typer.echo(f"API routes: {s['routes']}  Dependencies: {s['dependencies']}  Warnings: {s['warnings']}")
    for warning in data["warnings"][:10]:
        typer.echo(f"  warning: {warning}")


@app.command()
def generate(
    path: Path = typer.Argument(Path("."), help="Repository directory to document."),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output directory (default from autodoc.yml)."),
    config: Optional[Path] = typer.Option(None, "--config", "-c", help="Path to autodoc.yml."),
    overwrite: bool = typer.Option(False, "--overwrite", help="Overwrite pages that were edited by hand."),
    build: bool = typer.Option(True, "--build/--no-build", help="Build the MkDocs site after generation."),
) -> None:
    """Generate documentation for a repository."""
    cfg = _load_config(config, path)
    cfg["build_site"] = build and bool(cfg.get("build_site", True))
    out = (output or Path(cfg["output"])).resolve()
    result = _generate(path, out, cfg, overwrite=overwrite)
    typer.echo(f"Generated {len(result['pages'])} pages in {out / 'docs'}")
    typer.echo(f"Documentation health: {result['health']['score']} / 100 ({result['health']['grade']})")
    typer.echo(f"Change summary: {result['changes']['summary']}")
    if result.get("preserved_pages"):
        typer.echo(f"Preserved user-edited pages: {', '.join(result['preserved_pages'])}")
    if result["build"].get("status") == "ok":
        typer.echo(f"MkDocs site built in {out / 'site'}")
    elif result["build"].get("status") == "failed":
        typer.echo(f"MkDocs build failed: {result['build'].get('error', '')}", err=True)
        raise typer.Exit(code=1)


@app.command()
def check(
    path: Path = typer.Argument(Path("."), help="Repository directory to check."),
    config: Optional[Path] = typer.Option(None, "--config", "-c", help="Path to autodoc.yml."),
    min_score: Optional[float] = typer.Option(None, "--min-score", help="Minimum documentation health score (0-100)."),
    as_json: bool = typer.Option(False, "--json", help="Print the result as JSON."),
) -> None:
    """Check documentation health. Exit code 1 when the score is below the threshold."""
    cfg = _load_config(config, path)
    threshold = float(min_score if min_score is not None else cfg.get("min_score", 70))
    analysis = _analyze(path, cfg)
    with tempfile.TemporaryDirectory() as tmp:
        result = generate_docs(
            analysis.to_dict(), Path(tmp) / "docs",
            max_diagram_nodes=int(cfg.get("max_diagram_nodes", 25)),
            settings={"theme": cfg.get("theme", "light"), "accent": cfg.get("accent", "teal")},
        )
    health = result["health"]
    if as_json:
        typer.echo(json.dumps(health, indent=2, sort_keys=True))
    else:
        typer.echo(f"Documentation health: {health['score']} / 100 ({health['grade']})  threshold: {threshold}")
        for m in health["metrics"]:
            score = f"{m['score']} / 100" if m["score"] is not None else "not applicable"
            typer.echo(f"  - {m['name']}: {score} (weight {m['weight'] * 100:.0f}%, effective {m['effective_weight'] * 100:.1f}%)")
        for rec in health["recommendations"][:10]:
            loc = f" ({rec['file']}:{rec.get('line')})" if rec.get("file") else ""
            typer.echo(f"  recommendation: {rec['message']}{loc}")
    if health["score"] is None or health["score"] < threshold:
        typer.echo(f"Documentation health check failed: score {health['score']} is below the threshold {threshold}.", err=True)
        raise typer.Exit(code=1)
    if not as_json:
        typer.echo("Documentation health check passed.")


@app.command()
def build(
    path: Path = typer.Argument(Path("."), help="Repository directory to document."),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output directory."),
    config: Optional[Path] = typer.Option(None, "--config", "-c", help="Path to autodoc.yml."),
    overwrite: bool = typer.Option(False, "--overwrite", help="Overwrite pages that were edited by hand."),
) -> None:
    """Generate documentation and build the MkDocs site."""
    cfg = _load_config(config, path)
    cfg["build_site"] = True
    out = (output or Path(cfg["output"])).resolve()
    result = _generate(path, out, cfg, overwrite=overwrite)
    if result["build"].get("status") != "ok":
        typer.echo(f"MkDocs build failed: {result['build'].get('error', '')}", err=True)
        raise typer.Exit(code=1)
    typer.echo(f"MkDocs site built in {out / 'site'}")
    typer.echo(f"Documentation health: {result['health']['score']} / 100 ({result['health']['grade']})")


@app.command()
def export(
    path: Path = typer.Argument(Path("."), help="Repository directory to document."),
    format: str = typer.Option("all", "--format", "-f", help="markdown | mkdocs | site | diagrams | health | all"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output file."),
    config: Optional[Path] = typer.Option(None, "--config", "-c", help="Path to autodoc.yml."),
) -> None:
    """Generate documentation and export it."""
    if format not in {"markdown", "mkdocs", "site", "diagrams", "health", "all"}:
        _fail("Unsupported format. Use markdown, mkdocs, site, diagrams, health or all.")
    cfg = _load_config(config, path)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "project"
        result = _generate(path, work, {**cfg, "build_site": format in {"site", "all"}})
        slug = "".join(c if c.isalnum() or c in "-_." else "-" for c in path.resolve().name.strip()) or "project"
        docs = work / "docs"
        target = output or Path(f"{slug}-{format}" + (".zip" if format in {"markdown", "diagrams", "site", "all"} else (".yml" if format == "mkdocs" else ".json")))
        if format == "mkdocs":
            cfg_path = write_mkdocs_config(work, docs, path.resolve().name, sorted(result["pages"].keys()),
                                           theme=cfg.get("theme", "light"), accent=cfg.get("accent", "teal"))
            target.write_bytes(cfg_path.read_bytes())
        elif format == "health":
            target.write_text(json.dumps(result["health"], indent=2, sort_keys=True), encoding="utf-8")
        else:
            with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
                if format == "markdown":
                    for md in sorted(docs.rglob("*.md")):
                        zf.write(md, md.relative_to(docs).as_posix())
                elif format == "diagrams":
                    for mmd in sorted((work / "diagrams").glob("*.mmd")):
                        zf.write(mmd, f"diagrams/{mmd.name}")
                elif format == "site":
                    if result["build"].get("status") != "ok":
                        _fail("MkDocs build failed: " + str(result["build"].get("error", "")))
                    for f in sorted((work / "site").rglob("*")):
                        if f.is_file():
                            zf.write(f, "site/" + f.relative_to(work / "site").as_posix())
                else:
                    for md in sorted(docs.rglob("*.md")):
                        zf.write(md, "docs/" + md.relative_to(docs).as_posix())
                    pages = sorted(result["pages"].keys())
                    cfg_path = write_mkdocs_config(work, docs, path.resolve().name, pages,
                                                   theme=cfg.get("theme", "light"), accent=cfg.get("accent", "teal"))
                    zf.write(cfg_path, "mkdocs.yml")
                    for mmd in sorted((work / "diagrams").glob("*.mmd")):
                        zf.write(mmd, f"diagrams/{mmd.name}")
                    zf.writestr("documentation-health.json", json.dumps(result["health"], indent=2, sort_keys=True))
                    zf.writestr("README.txt", "Build with: mkdocs build --strict -f mkdocs.yml\n")
    typer.echo(f"Exported {format} to {target}")


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", "--host", help="Bind host."),
    port: int = typer.Option(8000, "--port", help="Bind port."),
) -> None:
    """Start the Auto Documenter web application (API and built frontend)."""
    import uvicorn
    uvicorn.run("app.main:app", host=host, port=port, app_dir=str(_BACKEND))


if __name__ == "__main__":
    app()
