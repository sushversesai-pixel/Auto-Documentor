# Security model

## Data and trust boundaries

- **Untrusted:** repository source code, docstrings, README content, package manifests, ZIP archives,
  repository names, branch names, MkDocs files inside imported repositories, API request bodies.
- **Trusted:** application code, generated MkDocs configuration, environment variables, the SQLite
  database and server-side paths under `AUTODOC_DATA_DIR`.
- Imported code is never imported, compiled, installed or executed. Git hooks, submodules, Git LFS
  objects, build scripts and package managers are never run.

## Implemented controls

### Repository ingestion

- GitHub URLs must use `https` and the host `github.com` or `www.github.com`. No credentials, ports,
  query strings or fragments. Owner, repository and reference are validated with strict patterns.
  This blocks SSRF to private networks, localhost and cloud metadata endpoints.
- Git runs with an argument array, hooks disabled (`core.hooksPath=`), no submodules, no prompts, no
  system config and a timeout. `.git` metadata is removed after clone.
- ZIP archives: compressed size limit (25 MB), uncompressed size limit (100 MB), entry count limit (1500),
  file size limit (1 MB per analyzed file; larger files are skipped), rejection of path traversal,
  absolute paths, Windows drive paths, symlink entries and encrypted entries. Extraction writes files
  manually; permissions from the archive are not trusted.

### Static analysis and redaction

- Only text files are read as bytes; no deserialization of repository data, no `eval`, no `exec`, no
  dynamic imports of repository code.
- XML manifests are parsed with `defusedxml`.
- Sensitive files (`.env*`, keys, certificates, credentials) are excluded before analysis.
- Secret-like values are redacted from docstrings and excerpts. Raw source content is not logged.

### Web application

- **Session isolation:** signed HttpOnly cookie (`SameSite=Lax`, `Secure` on HTTPS). Projects are owned
  by a session id; all project routes check ownership and return 404 otherwise.
- **CSRF:** state-changing API requests require the custom header `X-Requested-With: autodoc`. Requests
  with a mismatched `Origin` header are rejected.
- **Security headers:** `Content-Security-Policy` (self only scripts, no framing, no objects),
  `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`,
  `Permissions-Policy`.
- **Input validation:** Pydantic models with length limits, page path checks, archive and repository
  validation, settings normalization.
- **Rate and resource limits:** 2 active jobs per session, 20 projects per session, bounded worker
  threads, file repository and archive limits, analysis time budget, MkDocs build timeout, 500 KB page
  edit limit.
- **Cleanup:** projects older than the retention period (24 hours in demo mode, 168 hours in local mode)
  and their source, docs and site files are deleted at startup. Deleting a project removes its directory.
- **Job recovery:** interrupted jobs are marked failed on restart; they are never shown as complete.

### Generated content and preview

- Generated Markdown is treated as untrusted. The frontend renders it with `react-markdown` without raw
  HTML, so embedded HTML and scripts are shown as text.
- Mermaid uses `securityLevel: 'strict'`; labels are sanitized and quoted; identifiers are generated, not
  taken from source content.
- MkDocs configuration is generated from a trusted template. Repository-provided `mkdocs.yml`, hooks,
  plugins and themes are never loaded. MkDocs builds use an argument array.
- Generated text escapes `<`, `>`, backticks and table pipes.
- The built MkDocs site is not served from the application origin; it is provided as a ZIP export.
  The MkDocs site loads Mermaid from a pinned CDN URL for diagram rendering; this is the only external
  asset in generated documentation.

### Secrets and configuration

- Secrets come from environment variables only. `.env.example` contains placeholders only. Filled
  `.env` files are ignored by Git.
- `.gitignore` excludes databases, generated docs, virtual environments and local data directories.

## Privacy: what is stored, sent and deleted

| Data | Where | When deleted |
| --- | --- | --- |
| Imported source code | `AUTODOC_DATA_DIR/projects/<id>/source` | On project delete, cleanup after retention, or server storage reset |
| Generated and edited Markdown, MkDocs site | `AUTODOC_DATA_DIR/projects/<id>/` | Same as above |
| Project metadata, jobs, analysis summary | SQLite database in `AUTODOC_DATA_DIR` | Same as above |
| Session cookie | Browser | 7 days or when cookies are cleared |

Nothing is sent to third parties. There is no analytics, telemetry or remote logging. Optional AI is
disabled by default; when enabled by the server and consented to per project, only short redacted
signatures and docstrings are sent to a local Ollama endpoint. Public demo mode disables AI entirely.

## Deployment modes

- **Local mode** (`AUTODOC_MODE=local`): GitHub import, ZIP upload, samples, all exports, optional AI.
- **Public demo mode** (`AUTODOC_MODE=demo`): GitHub import and samples, ZIP upload disabled (403),
  AI disabled, projects kept for 24 hours. Free hosting filesystems may be ephemeral, so projects may
  disappear on restart. The public deployment is intended for demonstration and evaluation.

## Known residual risks

- Static analyzers are not security tools; they may miss code or misinterpret syntax, but they never
  execute it.
- Git clone relies on the installed Git binary and its network behavior. A malicious public repository
  can still consume resources up to the configured limits.
- Stored XSS risk is reduced by rendering without raw HTML and by escaping generated text; new rendering
  paths must keep the same rules.
- The public demo runs on free hosting with limited CPU and memory; large repositories are rejected or
  truncated by limits.
- Optional AI output is unverified. Injection defenses include treating source as data, rejecting
  suspicious output and labelling AI text; they are not a complete defense against model errors.
