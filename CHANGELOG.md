# Changelog

All notable changes to Auto Documenter are listed here. Format based on Keep a Changelog.

## [2.0.1] - 2026-12-31

### Fixed

- Reject GitHub repositories larger than the configured limit before cloning them, so an anonymous
  visitor cannot fill the public demo instance with a multi-gigabyte repository.
- Run retention cleanup in a daemon thread so projects expire on a long-running instance, not only
  after a server restart.

### Changed

- Version bumped to 2.0.1.

## [2.0.0] - 2026-12-31

### Added

- Shared static analysis engine: Python AST analyzer (symbols, signatures, docstrings, decorators,
  FastAPI/Flask routes, environment reads, entry points); JavaScript/TypeScript and Java pattern
  analyzers; manifest parsing for `requirements.txt`, `pyproject.toml`, `package.json`, `pom.xml` and
  Gradle.
- Secret file exclusion, secret redaction, size/file/time limits and per-file analysis status.
- Deterministic Markdown generation with 17 page kinds, source references, generated summaries separate
  from source-authored docstrings, and explicit "unavailable" markers instead of invented content.
- Mermaid diagrams: architecture overview, module dependencies, packages, class inheritance and API
  route map, with sanitized labels and node limits.
- Documentation health engine with six weighted metrics, not-applicable handling, weight
  redistribution, recommendations with source locations, and JSON/Markdown reports.
- Incremental regeneration with a manifest of source hashes and per-page source maps, symbol and route
  signatures, change summary, and preservation of manual edits unless overwrite is requested.
- Trusted MkDocs configuration generation and strict site build with Material theme, search, dark mode
  and Mermaid support.
- Exports: Markdown ZIP, MkDocs config, built site ZIP, diagrams ZIP, health report JSON/Markdown and
  combined archive.
- Safe ingestion: GitHub HTTPS URL validation with shallow clone and disabled hooks/submodules; ZIP
  extraction with traversal, absolute path, symlink, encryption, count and size checks.
- Optional local AI provider using Ollama, disabled by default and in demo mode, with explicit consent,
  output validation and graceful fallback.
- CLI `autodoc`: `init`, `analyze`, `generate`, `check`, `build`, `export`, `serve`.
- New React + TypeScript + Vite single-page application served by FastAPI: landing, dashboard, import,
  project overview, documentation workspace, architecture explorer, health centre, settings and help.
- Session-isolated projects, CSRF header and origin checks, security headers and CSP.
- Public demo mode (`AUTODOC_MODE=demo`) with ZIP upload and AI disabled and 24 h retention.
- Sample projects for Python, JavaScript and Java.
- Test suites: backend pytest (107 tests plus 1 platform skip, 87% coverage), frontend Vitest
  (20 tests), end-to-end Playwright (3 tests).
- Evaluation script with recorded results and controlled fixture expectations.
- Project documentation set (architecture, analysis engine, scoring methodology, API reference,
  security model, threat model, deployment, testing, evaluation, limitations, user guide, CLI guide,
  demo script, interview guide, implementation plan) and MkDocs Material site.
- GitHub Actions CI: lint, security scans, dependency audits, tests, end-to-end tests, docs strict
  build, secret scanning and Docker build with smoke test. GitHub Pages workflow for this documentation.
- Workflow template `workflows/docs-update.yml` for other repositories.
- Single-service multi-stage `Dockerfile`, `docker-compose.yml`, `.env.example` and `render.yaml`.

### Changed

- Rewrote the web frontend from Next.js to a Vite React single-page application served by FastAPI for
  single-service deployment.
- Upgraded dependencies to current maintained versions (FastAPI, SQLAlchemy, Pydantic, Typer, MkDocs
  Material, PyYAML and others).
- Replaced the previous documentation site with an accurate v2 documentation set.
- Moved documentation health to reproducible explicit rules; earlier claims without implementation were
  removed.

### Removed

- Gemini/Google generative AI integration and cloud AI dependency from the new engine.
- Generated-documentation claims that were not backed by working features.

### Notes

- Legacy v1 modules remain in the repository for reference and are not used by v2.
- No `LICENSE` file exists in the repository; the owner should add the intended licence.
- Password-protected or encrypted ZIP archives are rejected, not decrypted.
