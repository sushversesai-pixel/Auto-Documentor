# Interview guide

Beginner-friendly explanations of what Auto Documenter does, how it is built and where its limits are.

## What is Auto Documenter?

It is a developer tool that reads a code repository and writes documentation from what it finds. It
looks at source files, finds classes, functions, methods, parameters, API routes and dependencies, and
turns them into Markdown pages and a documentation website. It also scores how complete the
documentation is.

## How does the analysis work?

The analyzer reads files as text. For Python it uses the standard `ast` module, which gives a syntax
tree of the file without running it. For JavaScript, TypeScript and Java the analyzer uses patterns to
find classes, functions, parameters and routes. For each language it records source file paths, line
numbers and docstrings. It also reads dependency files such as `requirements.txt`, `package.json` and
`pom.xml`. All of this is static: the code is parsed, never executed.

## Why static analysis instead of running the code?

Safe and predictable. Running code from a stranger's repository on a server is dangerous. Static
analysis also works offline and quickly. The trade-off is that dynamic behavior, such as routes
registered at runtime, cannot be seen.

## How is documentation generated?

A generator takes the analysis result and builds a fixed set of pages: overview, getting started,
structure, architecture, module, class and function references, API routes, dependencies,
configuration, usage, testing, health and limitations. Templates are deterministic, so the same source
gives the same pages. When information is missing, the page says it is unavailable instead of inventing
it. Generated summaries are labelled separately from source-authored docstrings.

## What is the manifest and how does incremental regeneration work?

Each generated page records which source files it depends on. The manifest stores a SHA-256 hash for
every file and for every page, plus signatures of symbols and routes. When sources change, the engine
compares hashes to find added, modified and deleted files. Pages that depend on changed files are
marked to regenerate; others stay. If dependencies change, everything is regenerated. Manually edited
pages are kept unless overwrite is requested.

## How is documentation health scored?

Six metrics with fixed weights: public symbol docstring coverage 30%, essential sections 20%, parameter
and return docs 15%, internal link integrity 15%, freshness 10%, configuration docs 10%. If a metric
cannot be measured, for example there are no environment variables, it is marked not applicable and
its weight is shared proportionally among measured metrics. The final score is a weighted average of
measured metrics only. Each metric has an explicit rule and produces recommendations with file names
and line numbers. It measures documentation completeness, not code quality.

## How are diagrams made?

Mermaid diagrams are built from relationships found in the analysis: module imports, package grouping,
class inheritance, route decorators and a high-level overview. Identifiers are generated and labels are
sanitized and quoted so repository text cannot inject diagram code. Large graphs are grouped by
directory or limited in size.

## How is the MkDocs site built safely?

The application writes its own `mkdocs.yml` from a trusted template. It never reads the imported
repository's MkDocs configuration, hooks, plugins or themes. MkDocs runs as a separate process with an
argument array and strict mode. Generated Markdown escapes raw HTML, and the built site is provided as
a ZIP export instead of being served from the application origin.

## How are visitors kept separate?

A signed cookie identifies a browser session. Each project stores its session id. Every API route
loads the project and returns 404 if the session does not match. State-changing requests must include a
custom header, which cross-site forms cannot set, and the Origin header is checked when present.

## What security threats did you handle?

ZIP path traversal, ZIP bombs, symlink entries, SSRF through repository URLs, command injection through
Git arguments, untrusted code execution, cross-site scripting in Markdown preview, Mermaid injection,
secret leakage in docstrings, unsafe XML/TOML/YAML parsing, denial of service through size and job
limits, and cross-project data exposure. Tests cover each of these.

## What are the limitations?

JavaScript, TypeScript and Java analysis is pattern-based and can be partial. Runtime behavior is not
observed. Health scores depend on docstring style conventions. The public demo has no accounts, uses
ephemeral storage, and disables ZIP upload and AI. Optional AI only talks to a local Ollama endpoint.

## What would you improve next?

Tree-sitter parsers for more accurate multi-language analysis, richer diff-aware regeneration using
symbol-level impact, a side-by-side Markdown editor, and optional per-user accounts with encrypted
storage on a persistent host.

## Technology choices in one line each

- **FastAPI + Pydantic:** typed API with request validation and automatic OpenAPI docs.
- **SQLAlchemy + SQLite:** simple, file-based storage with no external database service.
- **React + TypeScript + Vite:** fast single-page frontend that builds to static assets served by FastAPI.
- **Typer:** CLI that calls the same Python engine as the web app.
- **MkDocs Material:** mature documentation website with search, themes and code highlighting.
- **Mermaid:** text-based diagrams that are safe to generate and easy to export.
- **Jinja2 templates:** not used for the v2 generator; output is built with deterministic Python formatting.
- **Playwright, Vitest, pytest:** browser, component and backend tests across the whole product.
