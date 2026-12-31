# Testing

## How to run the tests

=== "Windows PowerShell"

    ```powershell
    backend\venv\Scripts\python.exe -m pytest --cov=app --cov=cli --cov-report=term
    cd frontend
    npm test
    npm run lint
    npm run typecheck
    cd ..
    npm run test:e2e
    ```

=== "Linux and macOS"

    ```bash
    backend/venv/bin/python -m pytest --cov=app --cov=cli --cov-report=term
    cd frontend
    npm test
    npm run lint
    npm run typecheck
    cd ..
    npm run test:e2e
    ```

End-to-end tests build the frontend first (`cd frontend && npm run build`) because the test server serves
`frontend/dist`. Playwright needs a browser: `npx playwright install chromium`.

## Test suites and coverage

### Backend (`backend/tests/`, pytest)

| File | Focus |
| --- | --- |
| `test_security_ingest.py` | Secret redaction, sensitive paths, GitHub URL and ref validation, ZIP traversal, absolute paths, symlink entries, encryption flags, size/count limits, permissions. |
| `test_analysis.py` | Python AST symbols, parameters, docstrings, routes, config vars, dependencies; JavaScript and Java symbols, JSDoc/Javadoc, routes, manifests; malformed files, unsupported languages, excluded/sensitive files, symlink skipping, analysis limits, Flask routes, pyproject and Gradle manifests. |
| `test_health.py` | Weights sum to one, each metric rule, not-applicable metrics, weight redistribution and weighted average formula, broken link detection, stale page detection. |
| `test_generation.py` | Expected pages, determinism, unavailable-information markers, manual edit preservation and overwrite, incremental add/modify/delete and dependency-change full regeneration, HTML/Mermaid injection escaping, diagram grouping and node limits. |
| `test_mkdocs_exports.py` | Trusted MkDocs config, strict build, malicious repository config ignored, injected HTML escaped in output, export ZIP contents and safe filenames. |
| `test_ai.py` | Disabled by default, demo restriction, consent requirement, local endpoint only, output validation, graceful fallback. |
| `test_api.py` | Health/meta, CSRF and origin checks, security headers, full sample flow, exports, edit and regenerate, path traversal, invalid GitHub input, ZIP upload flow and unsafe archive rejection, demo restrictions, session isolation, delete cleanup, interrupted job recovery, retention cleanup, job limits. |
| `test_cli.py` | Version, help, analyze JSON, invalid path exit code, init, generate incremental, check exit codes, build, exports. |

Run result at the time of release: **107 passed, 1 skipped** (symlink creation is unavailable without
elevation on Windows; the test runs on Linux CI). Backend coverage of `app` and `cli`: **87% total**;
the core analysis and generation modules are between 81% and 98%.

### Frontend (`frontend/src/test/`, Vitest + Testing Library)

- Landing identity, tagline and links.
- Theme switching and persistence.
- API error handling.
- Project overview metrics, export links and error state.
- Settings and help: supported languages, privacy, generation defaults persistence.
- Dashboard list, health summary and empty state.
- Repository import: URL validation, GitHub submit payload, sample submit, ZIP validation, demo restriction, server error display.
- Documentation workspace: page list, safe Markdown rendering, Mermaid block, search, manual edit and save, regeneration progress and change summary.
- Health centre: score, metric table, not-applicable handling, recommendations, export links.
- Architecture explorer: diagram selection, Mermaid source toggle, export link, empty state.

Run result: **20 passed** (3 files).

### End-to-end (`e2e/app.spec.ts`, Playwright)

One serial workflow covers: open the app, run a sample, view extracted metrics, open documentation,
inspect source references, edit a page, modify a controlled source file, regenerate and verify the manual
edit is kept and the changed module page is updated, view Mermaid diagrams, view health results, export
Markdown and MkDocs config, build the exported site with `mkdocs build --strict`, download diagrams and
health reports, and verify another browser session gets 404 for the project and its exports. Two more
tests cover invalid URLs, unsafe archive rejection, theme switching, dashboard listing and settings.

Run result: **3 passed**.

## CI

`.github/workflows/ci.yml` runs Ruff, Bandit, pip-audit, backend tests with coverage, frontend
typecheck/lint/tests/build, npm audit, Playwright end-to-end tests, MkDocs strict build, Gitleaks secret
scanning and a Docker image build with a container health smoke test. Permissions are restricted to
`contents: read`. The workflow does not claim that passing scans proves security.

## Test design notes

- The tests use controlled fixtures with known expected symbols, routes and dependencies so extraction
  counts can be compared against expected values.
- Security assertions are not weakened to make tests pass; for example unsafe archives must fail and
  non-owner sessions must receive 404.
- Frontend tests mock `fetch` with explicit route handlers and mock Mermaid rendering; end-to-end tests
  use the real backend, real files and a real browser.
