# CLI reference

The `autodoc` command uses the same analysis and generation engine as the web application. It is
installed from the repository with `pip install -e .` (not published on PyPI).

## Commands

| Command | Description |
| --- | --- |
| `autodoc init [PATH] [--force]` | Create `autodoc.yml` in PATH (or the current directory). Refuses to overwrite without `--force`. |
| `autodoc analyze PATH [--json] [-c CONFIG]` | Analyze a repository and print extracted counts, languages, routes, dependencies and warnings. Does not write files. |
| `autodoc generate PATH [-o OUT] [-c CONFIG] [--overwrite] [--build/--no-build]` | Generate documentation into `OUT/docs`, write `OUT/diagrams/*.mmd`, and build the MkDocs site into `OUT/site`. |
| `autodoc check PATH [-c CONFIG] [--min-score N] [--json]` | Compute documentation health in a temporary directory. Exits with code 1 when the score is missing or below the threshold. |
| `autodoc build PATH [-o OUT] [-c CONFIG] [--overwrite]` | Generate documentation and build the MkDocs site in strict mode. |
| `autodoc export PATH [--format FORMAT] [-o FILE] [-c CONFIG]` | Generate documentation and export `markdown`, `mkdocs`, `site`, `diagrams`, `health` or `all`. |
| `autodoc serve [--host HOST] [--port PORT]` | Start the web application (API and built frontend). |
| `autodoc --version`, `autodoc --help` | Show version or help. |

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Success. |
| 1 | Documentation health is below the threshold, a configuration file already exists, or a build failed. |
| 2 | Invalid arguments, missing path, unreadable configuration, or unsupported export format. |

## Configuration file: `autodoc.yml`

The CLI reads `autodoc.yml` from the target directory, then the current directory, unless `--config` is given.

```yaml
output: autodoc-docs
exclude: []
min_score: 70
theme: light
accent: teal
build_site: true
max_diagram_nodes: 25
use_ai: false
ai_consent: false
```

- `exclude`: list of file or folder names to skip.
- `min_score`: default threshold for `check` (0-100).
- `theme`: `light` (with dark toggle) or `dark` for the generated MkDocs website.
- `accent`: Material theme colour.
- `use_ai` and `ai_consent`: reserved for the optional AI provider; the CLI currently uses deterministic generation only.

## Local development installation

=== "Windows PowerShell"

    ```powershell
    backend\venv\Scripts\python.exe -m pip install -e . --no-deps
    backend\venv\Scripts\autodoc.exe --version
    backend\venv\Scripts\autodoc.exe analyze examples\sample-python
    backend\venv\Scripts\autodoc.exe generate examples\sample-python --output autodoc-docs
    backend\venv\Scripts\autodoc.exe check examples\sample-python --min-score 70
    backend\venv\Scripts\autodoc.exe build examples\sample-python --output autodoc-docs
    backend\venv\Scripts\autodoc.exe export examples\sample-python --format markdown --output docs.zip
    ```

=== "Linux and macOS"

    ```bash
    backend/venv/bin/python -m pip install -e . --no-deps
    backend/venv/bin/autodoc --version
    backend/venv/bin/autodoc analyze examples/sample-python
    backend/venv/bin/autodoc generate examples/sample-python --output autodoc-docs
    backend/venv/bin/autodoc check examples/sample-python --min-score 70
    backend/venv/bin/autodoc build examples/sample-python --output autodoc-docs
    backend/venv/bin/autodoc export examples/sample-python --format markdown --output docs.zip
    ```

On Windows, `python -m cli.autodoc_cli ...` works as an alternative when the `.exe` shim is not usable from your shell.

## Continuous integration

Use `autodoc check . --min-score 70` as a CI gate. The repository includes a workflow template in
`workflows/docs-update.yml`. It analyzes, generates, checks the health threshold and uploads the
documentation as an artifact. It does not push to your repository and does not deploy to GitHub Pages
unless you enable that in your own workflow.
