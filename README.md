# Auto Documenter

**From source code to living documentation.**

Auto Documenter is a developer productivity platform. It analyzes a repository with static analysis,
generates deterministic Markdown documentation and MkDocs websites, draws Mermaid architecture
diagrams from extracted relationships, scores documentation health, and supports incremental
regeneration with manual edits preserved.

The core works without AI, without an API key and offline after installation.

[![version](https://img.shields.io/badge/version-2.0.1-teal)](CHANGELOG.md)
[![CI](https://github.com/sushversesai-pixel/Auto-Documentor/actions/workflows/ci.yml/badge.svg)](https://github.com/sushversesai-pixel/Auto-Documentor/actions/workflows/ci.yml)

## Links

- **Repository:** <https://github.com/sushversesai-pixel/Auto-Documentor>
- **Documentation website:** <https://sushversesai-pixel.github.io/Auto-Documentor/>
- **Latest release:** <https://github.com/sushversesai-pixel/Auto-Documentor/releases/tag/v2.0.1>
- **Previous release:** <https://github.com/sushversesai-pixel/Auto-Documentor/releases/tag/v2.0.0>
- **Final report:** [FINAL_REPORT.md](FINAL_REPORT.md)
- **Public demo application:** <https://auto-documenter.onrender.com> (Render free tier, demo mode).
  The filesystem is ephemeral, so projects can disappear after a restart or redeploy. See
  [Deployment](docs/DEPLOYMENT.md).

## Features

| Area | What is implemented |
| --- | --- |
| Repository import | Public GitHub URL (shallow, hooks disabled, no submodules), ZIP archives in local mode, bundled sample projects, local directories in the CLI. |
| Static analysis | Python AST analyzer; JavaScript, TypeScript and Java pattern analyzers; manifests: `requirements.txt`, `pyproject.toml`, `package.json`, `pom.xml`, Gradle. |
| Documentation | Deterministic pages: overview, getting started, structure, architecture, module, class, function, API, dependencies, configuration, usage, testing, health, limitations. No invented facts; missing information is marked unavailable. |
| Mermaid diagrams | Overview, module dependencies, packages, class inheritance, API route map. Sanitized labels, node limits, `.mmd` export. |
| Documentation health | Six weighted metrics with explicit rules, not-applicable handling, weight redistribution, recommendations with source locations, JSON and Markdown reports. |
| Incremental updates | SHA-256 source hashes, per-page source maps, symbol and route signatures, change summary, manual edits preserved unless overwrite is requested. |
| MkDocs website | Trusted generated `mkdocs.yml`, Material theme, search, dark mode, Mermaid, strict build. |
| Exports | Markdown ZIP, MkDocs config, built site ZIP, diagrams ZIP, health report, combined archive. |
| Security | Validated GitHub URLs, safe ZIP extraction, secret file exclusion and redaction, raw HTML not rendered, Mermaid strict mode, session isolation, CSRF header, CSP, rate and size limits. |
| Web app | React + TypeScript + Vite single-page app served by FastAPI: landing, dashboard, import, overview, documentation workspace, architecture explorer, health centre, settings and help. |
| CLI | Typer-based `autodoc`: `init`, `analyze`, `generate`, `check`, `build`, `export`, `serve`. |
| Optional AI | Local Ollama only, disabled by default and in the public demo, explicit consent, labelled output, graceful fallback. |

## Architecture

```mermaid
flowchart LR
    UI["React SPA"] --> API["FastAPI"]
    CLI["autodoc CLI"] --> ENGINE["Analysis + generation engine"]
    API --> JOBS["Bounded job runner"]
    JOBS --> INGEST["GitHub / safe ZIP ingestion"]
    JOBS --> ENGINE
    ENGINE --> DOCS["Markdown + manifest"]
    ENGINE --> MERMAID["Mermaid diagrams"]
    ENGINE --> HEALTH["Health score"]
    DOCS --> MKDOCS["MkDocs strict build"]
    API --> DB["SQLite"]
```

Full details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Screenshots

Captured from the live public demo at 1440x900.

| Landing | Project overview |
| --- | --- |
| ![Landing](docs/screenshots/landing.png) | ![Project overview](docs/screenshots/project-overview.png) |

| Dashboard | Documentation workspace |
| --- | --- |
| ![Dashboard](docs/screenshots/dashboard.png) | ![Documentation workspace](docs/screenshots/documentation-workspace.png) |

| Architecture explorer | Health centre |
| --- | --- |
| ![Architecture explorer](docs/screenshots/architecture-explorer.png) | ![Health centre](docs/screenshots/health-centre.png) |

## Quick start

### Docker

```bash
docker compose up --build -d
```

Open <http://127.0.0.1:8000>. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for demo mode and cloud deployment.

### Local from source

=== "Windows PowerShell"

    ```powershell
    git clone https://github.com/sushversesai-pixel/Auto-Documentor.git
    cd Auto-Documentor
    python -m venv backend\venv
    backend\venv\Scripts\python.exe -m pip install --upgrade pip
    backend\venv\Scripts\python.exe -m pip install -r requirements.lock
    backend\venv\Scripts\python.exe -m pip install -e . --no-deps
    cd frontend
    npm ci
    npm run build
    cd ..
    backend\venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
    ```

=== "Linux and macOS"

    ```bash
    git clone https://github.com/sushversesai-pixel/Auto-Documentor.git
    cd Auto-Documentor
    python3 -m venv backend/venv
    backend/venv/bin/python -m pip install --upgrade pip
    backend/venv/bin/python -m pip install -r requirements.lock
    backend/venv/bin/python -m pip install -e . --no-deps
    cd frontend
    npm ci
    npm run build
    cd ..
    backend/venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
    ```

Open <http://127.0.0.1:8000>, then select **Try a sample project**.

### CLI

```bash
autodoc --version
autodoc analyze examples/sample-python
autodoc generate examples/sample-python --output autodoc-docs
autodoc check examples/sample-python --min-score 70
autodoc build examples/sample-python --output autodoc-docs
autodoc export examples/sample-python --format markdown --output docs.zip
```

See [docs/CLI_GUIDE.md](docs/CLI_GUIDE.md).

## Configuration

Copy `.env.example` to `.env` and set values. Never commit `.env`.

| Variable | Default | Purpose |
| --- | --- | --- |
| `AUTODOC_MODE` | `local` | `local` or `demo` (demo disables ZIP upload and AI, keeps projects 24 h). |
| `AUTODOC_DATA_DIR` | `backend/data` | SQLite database, sources, generated docs and sites. |
| `AUTODOC_SECRET_KEY` | random per process | Signs session cookies. Set in production. |
| `AUTODOC_RETENTION_HOURS` | 168 local / 24 demo | Project cleanup age. |
| `AUTODOC_MAX_WORKERS` | 2 | Background worker threads. |
| `AUTODOC_MAX_ANALYSIS_SECONDS` | 60 | Analysis time budget. |
| `AUTODOC_AI_ENABLED` | false | Optional local Ollama summaries. |
| `AUTODOC_AI_ENDPOINT` | `http://127.0.0.1:11434` | Local Ollama endpoint only. |
| `AUTODOC_AI_MODEL` | `llama3.1` | Model name. |

## Tests and quality checks

=== "Windows PowerShell"

    ```powershell
    backend\venv\Scripts\python.exe -m pytest --cov=app --cov=cli --cov-report=term
    backend\venv\Scripts\python.exe -m ruff check backend/app backend/tests cli scripts
    backend\venv\Scripts\python.exe -m bandit -r backend/app cli -c pyproject.toml
    backend\venv\Scripts\python.exe -m pip_audit -r requirements.lock
    cd frontend; npm run typecheck; npm run lint; npm test; npm run build; cd ..
    npm run test:e2e
    backend\venv\Scripts\python.exe -m mkdocs build --strict
    ```

=== "Linux and macOS"

    ```bash
    backend/venv/bin/python -m pytest --cov=app --cov=cli --cov-report=term
    backend/venv/bin/python -m ruff check backend/app backend/tests cli scripts
    backend/venv/bin/python -m bandit -r backend/app cli -c pyproject.toml
    backend/venv/bin/python -m pip_audit -r requirements.lock
    (cd frontend && npm run typecheck && npm run lint && npm test && npm run build)
    npm run test:e2e
    backend/venv/bin/python -m mkdocs build --strict
    ```

Verified results at release time:

- Backend: 107 passed, 1 skipped; 87% coverage of `app` and `cli`.
- Frontend: 20 Vitest tests passed; typecheck, lint and production build passed.
- End-to-end: 3 Playwright tests passed (sample flow, incremental regeneration, manual edit preservation, diagrams, health, exports, strict build of exported site, isolation, unsafe inputs, theme, settings).
- Static checks: Ruff clean; Bandit clean; `pip-audit -r requirements.lock` no known vulnerabilities (clean environment); frontend `npm audit` no vulnerabilities.
- Docs: `mkdocs build --strict` passed.
- Docker: image `auto-documenter:2.0.0` built locally on Windows and in CI. A container was started in demo mode and verified with `GET /api/v1/health`, the web app, a sample analysis, export downloads and the CI container smoke test. See [FINAL_REPORT.md](FINAL_REPORT.md) for the exact status.

## Evaluation results

Measured with `scripts/evaluate.py` (raw data in `docs/evaluation_results.json`):

| Repository | Files analyzed | Symbols | Pages | Health | Strict build | Time (s) |
| --- | --- | --- | --- | --- | --- | --- |
| sample-python | 8 / 11 | 24 | 22 | 79.3 | ok | 3.16 |
| sample-javascript | 4 / 7 | 9 | 18 | 66.9 | ok | 2.91 |
| sample-java | 5 / 8 | 16 | 19 | 74.2 | ok | 3.01 |
| Auto Documenter | 217 / 404 | 968 | 231 | 56.2 | ok | 29.30 |
| psf/requests | 37 / 118 | 709 | 50 | 52.3 | ok | 10.14 |

Details and interpretation: [docs/EVALUATION.md](docs/EVALUATION.md).

## Documentation

- [Getting started](docs/GETTING_STARTED.md)
- [User guide](docs/USER_GUIDE.md)
- [CLI reference](docs/CLI_GUIDE.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Analysis engine](docs/ANALYSIS_ENGINE.md)
- [Scoring methodology](docs/SCORING_METHODOLOGY.md)
- [API reference](docs/API_REFERENCE.md)
- [Security model](docs/SECURITY_MODEL.md) and [Threat model](docs/THREAT_MODEL.md)
- [Deployment](docs/DEPLOYMENT.md)
- [Testing](docs/TESTING.md)
- [Evaluation](docs/EVALUATION.md)
- [Limitations](docs/LIMITATIONS.md)
- [Demo script](docs/DEMO_SCRIPT.md) and [Interview guide](docs/INTERVIEW_GUIDE.md)
- [Implementation plan](docs/IMPLEMENTATION_PLAN.md)
- [Final report](FINAL_REPORT.md)
- [Security policy](SECURITY.md), [Contributing](CONTRIBUTING.md), [Changelog](CHANGELOG.md)

Online: <https://sushversesai-pixel.github.io/Auto-Documentor/>

## Generate docs for your own repository

```yaml
# .github/workflows/autodoc.yml
name: Auto Documenter
on: [push]
permissions:
  contents: read
jobs:
  docs:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: pip install "git+https://github.com/sushversesai-pixel/Auto-Documentor.git@v2.0.0"
      - run: autodoc check . --min-score 70
      - run: autodoc build . --output autodoc-docs
      - uses: actions/upload-artifact@v4
        with:
          name: autodoc-documentation
          path: autodoc-docs
```

The full template is in [workflows/docs-update.yml](workflows/docs-update.yml). It does not push to
your repository.

## Security, privacy and limitations

- Imported code is never executed. Analysis is static.
- Projects are isolated by browser session; nothing is sent to third parties; there is no telemetry.
- See [SECURITY.md](SECURITY.md), [docs/SECURITY_MODEL.md](docs/SECURITY_MODEL.md) and [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md).
- JavaScript, TypeScript and Java analysis is pattern-based and partial; health scores measure
  documentation completeness only, not code quality or security. See [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

## Licence note

Earlier versions of this README claimed the MIT licence, but the repository does not contain a
`LICENSE` file. The repository owner should add the intended licence file. No licence text was added by
this upgrade because choosing a licence is the owner's decision.

## Repository layout

```
backend/app/        FastAPI app, analyzers, generators, services, security
backend/tests/      pytest suite
cli/                autodoc Typer CLI
frontend/           React + TypeScript + Vite app and Vitest tests
e2e/                Playwright end-to-end tests
examples/           bundled sample projects
docs/               documentation sources and evaluation results
scripts/            evaluation and helper scripts
workflows/          workflow template for other repositories
Dockerfile          single-service image (frontend build + backend runtime)
render.yaml         Render blueprint (demo mode)
```

Legacy v1 code (`backend/core`, `backend/api`, `backend/models`, `backend/main.py`, `legacy/`) is kept
for reference and is not used by v2.
