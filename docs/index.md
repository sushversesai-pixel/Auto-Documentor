# Auto Documenter

**From source code to living documentation.**

Auto Documenter is a developer productivity platform. It reads a software repository, extracts real
symbols, API routes and dependencies with static analysis, generates structured Markdown and MkDocs
websites, draws architecture diagrams from extracted relationships, and scores documentation health.

The core engine has no AI dependency. It works without an API key and without an internet connection
once dependencies are installed and the repository is available locally.

## What it does

- **Repository ingestion:** public GitHub URLs, ZIP archives (local mode), local directories through the CLI, and bundled sample projects.
- **Static analysis:** deep Python analysis with the standard AST module, and static analysis for JavaScript, TypeScript and Java. Dependency manifests: `requirements.txt`, `pyproject.toml`, `package.json`, `pom.xml`, Gradle.
- **Documentation generation:** deterministic Markdown pages: overview, getting started, structure, architecture, module/class/function/API references, dependencies, configuration, usage, testing, health and limitations.
- **Architecture diagrams:** Mermaid diagrams for module dependencies, packages, class inheritance, API routes and a high-level overview.
- **Documentation health:** a reproducible weighted score with explicit rules, not-applicable handling and actionable recommendations.
- **Incremental updates:** file hashes and per-page source maps detect changed files, symbols, routes and dependencies. Manual edits are preserved.
- **MkDocs websites:** a trusted, generated `mkdocs.yml` with Material theme, search, dark/light mode, code highlighting and Mermaid support, built in strict mode.
- **Exports:** Markdown ZIP, MkDocs config, built website ZIP, Mermaid sources, health reports (JSON or Markdown) and a combined archive.
- **CLI and web app:** both use the same analysis and generation engine.

## Project links

- Source code: <https://github.com/sushversesai-pixel/Auto-Documentor>
- Documentation website: <https://sushversesai-pixel.github.io/Auto-Documentor/>

## Start here

- [Getting started](GETTING_STARTED.md)
- [User guide](USER_GUIDE.md)
- [CLI reference](CLI_GUIDE.md)
- [Architecture](ARCHITECTURE.md)
- [Scoring methodology](SCORING_METHODOLOGY.md)
- [Security model](SECURITY_MODEL.md)
- [Deployment guide](DEPLOYMENT.md)
- [Evaluation results](EVALUATION.md)
- [Known limitations](LIMITATIONS.md)

## Important note

Documentation health is an indicator of documentation completeness. It is not proof of code quality,
correctness or security. Static analysis does not observe runtime behavior.
