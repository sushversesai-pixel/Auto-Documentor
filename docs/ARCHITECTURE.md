# Architecture

## Overview

Auto Documenter is a single deployable service: a FastAPI backend serves the REST API and the built
React single-page application. The CLI and the web application use the same analysis, generation,
health, Mermaid and MkDocs modules.

```mermaid
flowchart LR
    UI["React + TypeScript SPA (Vite)"] -->|"/api/v1"| API["FastAPI routes"]
    CLI["autodoc CLI (Typer)"] --> ENGINE
    API --> JOBS["Background job runner (bounded threads)"]
    JOBS --> INGEST["Ingestion: GitHub clone / safe ZIP"]
    JOBS --> ANALYZER["Static analyzers"]
    JOBS --> GEN["Markdown + Mermaid generator"]
    ANALYZER --> ENGINE
    GEN --> MKDOCS["Trusted MkDocs strict build"]
    GEN --> DOCS["docs/ + manifest.json"]
    API --> DB["SQLite (SQLAlchemy)"]
    API --> FS["Per-project storage (source, docs, site)"]
    GEN --> HEALTH["Documentation health engine"]
    ENGINE["Shared analysis/generation engine"] --> ANALYZER
    ENGINE --> GEN
```

## Backend modules

| Path | Responsibility |
| --- | --- |
| `backend/app/main.py` | App setup, session/session cookie, CSRF header and origin checks, security headers, SPA serving. |
| `backend/app/api/routes.py` | REST endpoints under `/api/v1`. Ownership checks on every project route. |
| `backend/app/services/ingest.py` | GitHub URL validation and shallow clone, safe ZIP validation and extraction. |
| `backend/app/services/analyzer.py` | File discovery, filtering, limits, secret redaction, manifest parsing, analyzer dispatch, aggregate statistics. |
| `backend/app/analyzers/` | Python (AST), JavaScript/TypeScript and Java static analyzers; dependency manifest parsers. |
| `backend/app/generators/markdown.py` | Deterministic Markdown pages, manifest, incremental change detection, manual-edit preservation. |
| `backend/app/generators/mermaid.py` | Mermaid diagrams from extracted relationships with sanitized labels and node limits. |
| `backend/app/services/health.py` | Six-metric documentation health score with weight redistribution. |
| `backend/app/services/mkdocs_builder.py` | Trusted `mkdocs.yml` generation and strict MkDocs build. |
| `backend/app/services/exports.py` | ZIP and report export builders. |
| `backend/app/services/projects.py` | Project lifecycle, bounded job runner, job recovery, retention cleanup, pipeline. |
| `backend/app/services/ai.py` | Optional local LLM provider abstraction, disabled by default. |
| `backend/app/security/` | Secret redaction, sensitive path rules, signed session cookies. |
| `backend/app/models/db.py` | SQLAlchemy models: Project and Job. |

## Frontend

The frontend is a React + TypeScript single-page app built with Vite. Screens: landing, dashboard,
import, project overview, documentation workspace, architecture explorer, health centre, settings and
help. It uses no UI framework and small shared components. The production build lives in
`frontend/dist` and is served by FastAPI.

## Data model and storage

- **SQLite** stores projects and jobs. Each project stores its analysis summary, health result, manifest,
  diagrams, change summary, build status and settings.
- **Per-project files** under `AUTODOC_DATA_DIR/projects/<id>/`: `source/` (downloaded repository),
  `docs/` (generated and edited Markdown + `manifest.json`), `docs/javascripts/`, `diagrams/*.mmd`,
  `mkdocs.yml` and `site/`.
- **Session isolation:** a project belongs to the browser session that created it. Every API route checks
  ownership and returns 404 for other sessions.

## Job processing

Analysis and generation run in a bounded thread pool (default 2 workers, configurable with
`AUTODOC_MAX_WORKERS`). Jobs move through `pending -> running -> completed | failed` and store progress
and step text. On startup, jobs left in `pending` or `running` are marked failed with an interruption
message; no interrupted job is reported as complete. A session can have at most two active jobs and at
most 20 projects. Old projects and their files are removed after the retention period.

## Key technical decisions

- **Static analysis only.** Imported code is never imported or executed.
- **Deterministic generation.** Output depends only on the analysis result, diagrams and settings. No
  timestamps are written into generated pages.
- **Manifest-based incremental generation.** Each page records the source files it depends on. Only pages
  whose sources changed are regenerated; pages marked as manually edited are preserved unless overwrite is
  requested.
- **Trusted MkDocs configuration.** The `mkdocs.yml` is always generated in code. Repository-supplied
  MkDocs configuration, hooks, plugins and themes are never loaded.
- **No AI requirement.** Optional AI is disabled by default, only uses local Ollama endpoints, requires
  explicit consent, and is always disabled in public demo mode.
- **Single service.** One Docker image contains the API, the built SPA and MkDocs. No Redis, message
  broker, paid database or separate microservices are needed.
