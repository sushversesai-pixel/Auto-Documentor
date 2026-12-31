# Security policy

## Reporting a vulnerability

Do not open a public issue for a security vulnerability. Use the repository's private vulnerability
reporting on GitHub (Security tab: "Report a vulnerability") or contact the repository owner directly.
Include the affected component, steps to reproduce, impact and, if possible, a suggested fix. Please
allow reasonable time for a fix before disclosure.

## Supported versions

| Version | Supported |
| --- | --- |
| 2.x | yes |
| 1.x (legacy) | no |

## Security model summary

- Imported repository content is always treated as untrusted data. Code is never imported, compiled,
  installed or executed.
- GitHub imports accept only `https://github.com/owner/repo`. ZIP extraction rejects traversal,
  absolute paths, symlinks and encrypted entries and enforces size and count limits.
- Sensitive files (`.env*`, keys, certificates, credentials) are excluded from analysis, and
  secret-like values in docstrings and excerpts are redacted.
- The frontend renders Markdown without raw HTML; Mermaid uses strict security mode.
- MkDocs configuration is generated from a trusted template. Repository-provided MkDocs files, hooks,
  plugins and themes are never loaded.
- Projects are isolated by a signed session cookie. State-changing API requests require the
  `X-Requested-With: autodoc` header and a matching `Origin` when present.
- The public demo disables ZIP upload and AI and keeps projects for 24 hours.
- Optional AI is disabled by default and only uses a local Ollama endpoint with explicit consent.

Full details: [docs/SECURITY_MODEL.md](docs/SECURITY_MODEL.md) and [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md).

## Secrets

Never commit credentials, `.env` files, private keys or tokens. Use environment variables or your
hosting provider's secret store. `.env.example` contains placeholders only. CI runs Gitleaks.

## Dependency management

Runtime dependencies are pinned in `requirements.lock` and in `pyproject.toml`. CI runs `pip-audit`,
`npm audit`, Ruff and Bandit. Update dependencies in a dedicated change and run the full test suite
after upgrades.
