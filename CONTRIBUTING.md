# Contributing to Auto Documenter

Thank you for helping improve Auto Documenter.

## Getting started

1. Fork or clone the repository and create a branch: `git checkout -b feature/short-description`.
2. Set up the backend and frontend as described in [README.md](README.md).
3. Make focused changes. Follow the existing structure:
   - `backend/app/analyzers`: language and manifest analysis
   - `backend/app/generators`: Markdown pages, manifest, Mermaid diagrams
   - `backend/app/services`: ingestion, health, MkDocs, exports, jobs, AI
   - `backend/app/api`: HTTP routes
   - `frontend/src`: React pages, components and API client
   - `cli/autodoc_cli.py`: CLI commands
4. Add or update tests for behavior changes and security rules.
5. Update documentation when behavior changes.

## Checks before a pull request

```bash
backend/venv/bin/python -m pytest --cov=app --cov=cli --cov-report=term
backend/venv/bin/python -m ruff check backend/app backend/tests cli scripts
backend/venv/bin/python -m bandit -r backend/app cli -c pyproject.toml
backend/venv/bin/python -m pip_audit -r requirements.lock
cd frontend && npm run typecheck && npm run lint && npm test && npm run build
cd .. && npm run test:e2e
backend/venv/bin/python -m mkdocs build --strict
```

On Windows use `backend\venv\Scripts\python.exe` and `backend\venv\Scripts\autodoc.exe`.

## Coding guidelines

- Python 3.11+, type hints, Ruff rules from `pyproject.toml`.
- Keep generation deterministic. Do not add timestamps or random values to generated pages.
- Never invent facts in generated documentation. Write "unavailable in analyzed repository" instead.
- Keep optional AI fully optional. The core must work offline and without an API key.
- TypeScript strict mode, no unused variables, ESLint rules from `frontend/eslint.config.js`.
- Keep the existing plain CSS design; no UI framework is required.

## Security rules

- Never execute imported repository code, installs, build scripts or hooks.
- Never load repository-provided `mkdocs.yml`, hooks, plugins or themes.
- Validate all paths, URLs, refs and archive entries.
- Always check project ownership in API routes and require the CSRF header on mutating requests.
- Render Markdown without raw HTML and escape generated text.
- Do not commit secrets. Do not weaken security tests to make them pass.

## Commit and pull request style

- Use short imperative commit subjects with a scope when useful: `analysis: detect Java records`.
- Describe what changed and why in the pull request. Include test results.
- Keep pull requests focused. Separate refactors from behavior changes.
- Do not force-push shared branches or rewrite release history.

## Reporting issues

Include steps to reproduce, expected and actual behavior, version, and environment (OS, Python and
Node versions). For security issues follow [SECURITY.md](SECURITY.md).

## Licence

The repository currently has no `LICENSE` file. By contributing you agree that your contribution may
be used under the licence the repository owner later adds.
