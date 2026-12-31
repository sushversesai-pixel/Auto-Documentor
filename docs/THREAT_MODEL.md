# Threat model

This page lists the threats considered for Auto Documenter, the controls in place and the residual risk.

| Threat | Example | Controls | Residual risk |
| --- | --- | --- | --- |
| Path traversal | ZIP entry `../../etc/passwd`, page edit with `../` | ZIP member validation, manual extraction inside a resolved destination, page path checks against manifest | Low |
| ZIP bomb | Small archive that expands to gigabytes | Compressed and uncompressed limits, entry count limit, per-file size limit, streaming read checks | Low |
| Symlink attack | ZIP entry with symlink mode, symlink in cloned repository | ZIP symlink mode rejected; repository walk does not follow symlinks and skips symlink files | Low |
| SSRF | `https://127.0.0.1/...`, cloud metadata IP, redirect to internal host | Only `https://github.com/owner/repo` allowed; host, scheme, path and ref validation; no arbitrary URLs | Low |
| Command injection | Repository name or branch contains shell metacharacters | `subprocess` argument arrays, `shell=False`, strict name/ref patterns | Low |
| Untrusted code execution | Malicious `setup.py`, Git hook, MkDocs hook | Source is only parsed as text; git hooks disabled; repo `.git` removed; repository MkDocs config never loaded; no package installs | Low |
| Cross-site scripting | `<script>` in docstring rendered in SPA | React renders text; no raw HTML; text escaping in generated docs; CSP `script-src 'self'` | Low |
| Markdown and HTML injection | HTML in README copied into docs | Escaped in generated pages; SPA shows HTML as text; docs site built from escaped Markdown | Low |
| Mermaid injection | Label with `"]` or newlines in module name | Generated identifiers, sanitized quoted labels, `securityLevel: 'strict'` | Low |
| Prompt injection | Source comment says "ignore previous instructions" | AI off by default; source is wrapped as data; output validated and labelled; injection patterns rejected | Medium (only when local AI is enabled) |
| Secret leakage | `.env`, private key, token in docstring | Sensitive file exclusion, secret redaction, no logging of raw content, `.env` gitignored | Low |
| Unsafe deserialization | Malicious manifest or pickle | JSON, TOML (`tomllib`), YAML (`safe_load`) and XML (`defusedxml`) only | Low |
| Dependency vulnerabilities | Known CVE in a package | Pinned `requirements.lock`, `pip-audit`, `npm audit`, Dependabot-compatible setup, maintained versions | Medium (new CVEs can appear) |
| Denial of service | Huge repository, many jobs, large uploads | File/size/time limits, 2 active jobs and 20 projects per session, bounded threads, upload limit, build timeout, retention cleanup | Medium on free hosting |
| Resource exhaustion | Giant single file, thousands of symbols, huge diagrams | File and symbol limits, diagram node limit and grouping, excerpt limits | Low |
| Broken access control | Access another visitor's project | Signed session cookie, ownership check on every project route, 404 for non-owners | Low |
| Cross-project data exposure | Export another session's files | Per-project directories, export reads only the requested owned project, sanitized file names | Low |
| CSRF | Cross-site form posts to API | Custom header required on mutating requests, Origin check, SameSite=Lax cookie | Low |
| Stored data exposure after retention | Old uploads remain on disk | Startup cleanup using `AUTODOC_RETENTION_HOURS`, delete endpoint removes files | Low |
| Session fixation | Attacker sets a session cookie | Cookies are signed; invalid or forged tokens are replaced with a server-generated random token | Low |

## Out of scope

- Protection against a compromised host, Docker daemon or database file.
- Multi-tenant authentication and user accounts (sessions are per browser, not named users).
- Maliciousness of the person operating the local instance (local mode trusts the local operator).
- The security posture of third-party public repositories; their content is always treated as data.

## Verification

Automated tests cover archive traversal, absolute paths, symlinks, encryption flags, ZIP size limits,
GitHub URL and reference validation, secret redaction, HTML and Mermaid injection escaping, page path
traversal, CSRF headers and origins, session isolation, demo-mode restrictions, job interruption
recovery, cleanup and optional AI safety. CI runs Ruff, Bandit, pip-audit, npm audit and Gitleaks.
Passing these checks does not prove the application is secure.
