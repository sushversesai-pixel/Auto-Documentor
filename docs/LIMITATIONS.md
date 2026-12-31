# Known limitations

## Analysis

- Static analysis only. Runtime behavior, middleware, dependency injection, reflection, dynamic imports
  and generated code are not observed.
- Python gets deep AST support. JavaScript, TypeScript and Java use pattern-based analyzers and may
  give partial results for complex syntax, decorators, nested functions and object-literal methods.
- API routes are detected only for common patterns: FastAPI and Flask decorators, Express-style
  `app.get`/`router.post`, and Spring mapping annotations.
- Dependency manifests: `requirements.txt`, `pyproject.toml`, `package.json`, `pom.xml` and Gradle.
  `setup.py`, `Pipfile`, `poetry.lock` and other formats are not parsed.
- Languages other than Python, JavaScript, TypeScript and Java are discovered and reported as
  unsupported, without symbol analysis.
- Very large repositories are truncated by limits and report warnings.

## Documentation generation

- Summaries are deterministic descriptions of extracted facts. They are not verified explanations.
- Installation and run commands come from manifests, entry points and README code blocks. They are
  never verified by running them.
- Usage examples are copied from the README when present; otherwise the page says examples are
  unavailable.
- Generated pages are English only.
- Diagram labels are limited in length and large graphs are grouped or truncated to stay readable.
- Diagram edges show import, inheritance and route relationships only, not runtime calls.

## Documentation health

- Measures documentation completeness only, not code quality, correctness or security.
- Docstring parsing works with common Google, Sphinx, JSDoc and Javadoc styles. Other formats may not
  be recognised.
- External link checking is disabled.
- Essential section checks use simple heading and keyword detection.

## Web application and hosting

- Projects are owned by a browser session cookie, not by user accounts. Clearing cookies loses access
  to earlier projects; the files remain until retention cleanup or deletion by the operator.
- The public demo mode disables ZIP upload and AI. Free hosting sleeps when idle and has an ephemeral
  filesystem, so projects can disappear on restart or redeploy.
- Only one active job per project and two active jobs per session are allowed.
- Markdown editing is plain text; there is no side-by-side preview while typing.
- There is no PDF export. The requested exports are implemented; PDF is optional and was not built.
- Tested on Windows and Linux (CI). Internet Explorer and unsupported browsers are out of scope.

## Optional AI

- Disabled by default. Only local Ollama endpoints are supported.
- The web UI applies AI summaries when the server enables AI and the import gives consent. The CLI
  uses deterministic generation only.
- AI output is labelled as unverified. Prompt injection defenses are best-effort.
- AI is always disabled in public demo mode.

## Packaging

- Not published on PyPI. Install from source or from the GitHub repository.
- The project does not include a `LICENSE` file in the repository. The earlier README stated MIT.
  The repository owner should add the intended licence file; no new licence was invented in this work.
