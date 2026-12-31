# API reference

Base path: `/api/v1`. Responses are JSON. State-changing requests (`POST`, `PUT`, `DELETE`) require the
header `X-Requested-With: autodoc`. If an `Origin` header is present, it must match the request host.

A signed `autodoc_session` cookie identifies the browser session. Every project endpoint checks that the
project belongs to the requesting session and returns 404 otherwise.

## System

| Method | Path | Description |
| --- | --- | --- |
| GET | `/health` | `{status, version, mode}`. Used for the health check. |
| GET | `/meta` | Product, version, mode, AI status, supported languages, limits and privacy text. |
| GET | `/samples` | List of bundled sample projects. |
| GET | `/projects` | Projects for this session (max 50, newest first). |

## Import

| Method | Path | Body | Result |
| --- | --- | --- | --- |
| POST | `/projects/github` | `{url, ref?, settings?}` | `202 {project_id, job}`. URL must be a public GitHub repository over HTTPS. |
| POST | `/projects/zip` | multipart `file` (.zip) and `settings` (JSON string) | `202 {project_id, job}`. Disabled with 403 in demo mode. |
| POST | `/projects/sample` | `{sample, settings?}` | `202 {project_id, job}`. `sample` is `sample-python`, `sample-javascript` or `sample-java`. |

Settings fields: `excludes` (string array), `overwrite`, `theme` (`light`/`dark`), `accent`,
`build_site`, `max_diagram_nodes` (5-60), `use_ai`, `ai_consent`.

Common errors: 400 validation error, 403 CSRF header missing or demo restriction, 404 unknown project,
413 archive too large, 429 job or project limit reached.

## Projects

| Method | Path | Description |
| --- | --- | --- |
| GET | `/projects/{id}` | Project detail: status, stats, analysis summary, health, changes, build, AI notes, manifest page flags, diagrams available, latest job. |
| GET | `/projects/{id}/job` | Latest job with `status` (`pending`, `running`, `completed`, `failed`), `progress` (0-100), `step`, `error`, `result`. |
| GET | `/projects/{id}/jobs` | Last 20 jobs. |
| POST | `/projects/{id}/regenerate` | `{overwrite?, settings?}`. Returns `202 {project_id, job}`. 409 when a job is active. |
| DELETE | `/projects/{id}` | Delete the project row and all its stored files. 409 when a job is active. |

## Documentation

| Method | Path | Description |
| --- | --- | --- |
| GET | `/projects/{id}/docs` | Page list: path, title, edited flag, generated flag, size. |
| GET | `/projects/{id}/docs/{page}` | Page content, edited/generated flags and source file list. |
| PUT | `/projects/{id}/docs/{page}` | `{content}`. Saves a manual edit (max 500,000 characters), marks the page as edited and marks the site build as stale. |

`{page}` must be an existing Markdown page from the manifest. Paths with `..` or a non-`.md` suffix are rejected.

## Architecture and health

| Method | Path | Description |
| --- | --- | --- |
| GET | `/projects/{id}/architecture` | `{diagrams: {name: mermaid source}, available: [names]}`. |
| GET | `/projects/{id}/diagrams/{name}` | Raw Mermaid source as a `.mmd` download. |
| GET | `/projects/{id}/health` | Full health result with metrics, recommendations and methodology. |

Diagram names: `architecture-overview`, `module-dependencies`, `packages`, `class-inheritance`,
`api-routes`.

## Exports

`GET /projects/{id}/export/{kind}`

| Kind | Result |
| --- | --- |
| `markdown` | ZIP of generated Markdown pages. |
| `mkdocs` | Generated `mkdocs.yml`. |
| `site` | ZIP of the built MkDocs website. Rebuilds the site first when it is stale or missing. |
| `diagrams` | ZIP with `diagrams/*.mmd`. |
| `health` | Health report. `?format=json` (default) or `?format=md`. |
| `all` | ZIP with `docs/`, `mkdocs.yml`, `diagrams/`, `documentation-health.json` and a short README. |

File names are sanitized from the project name. Export path traversal is not possible because the
server only reads its own generated directories.
