# Evaluation

This report uses measured results from `scripts/evaluate.py`. The raw data is in
`docs/evaluation_results.json`. Nothing is estimated or invented.

## Method

For each target repository, the script runs the same engine as the web application:

1. Analyze the repository with default limits and hidden-file exclusions.
2. Generate all documentation pages and Mermaid diagrams (node limit 25).
3. Build the MkDocs site with `--strict`.
4. Record file counts, symbol counts, routes, dependencies, pages, health metrics, duration and peak
   Python memory (traced with `tracemalloc`).

The controlled fixtures are the three bundled sample projects. Their expected counts were written before
the evaluation: `files_analyzed`, `symbols_extracted`, `routes`, `dependencies_detected`. The
`expected_check` field in the JSON shows expected and actual values and whether they match.

The external repository is cloned with the same safe GitHub ingestion code and evaluated with the same
defaults. No repository code is executed. The evaluation ran on Windows 11 with Python 3.11.9.

## Results

| Repository | Type | Files discovered | Files analyzed | Symbols | Routes | Dependencies | Pages | Health | Metric coverage | Strict build | Time (s) | Peak memory (MB) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| sample-python | bundled fixture | 11 | 8 | 24 | 4 | 3 | 22 | 79.3 | 100% | ok | 3.16 | 2.3 |
| sample-javascript | bundled fixture | 7 | 4 | 9 | 4 | 2 | 18 | 66.9 | 100% | ok | 2.91 | 1.5 |
| sample-java | bundled fixture | 8 | 5 | 16 | 3 | 2 | 19 | 74.2 | 90% | ok | 3.01 | 1.9 |
| Auto Documenter (own repository) | own repository | 404 | 217 | 968 | 12 | 10 | 231 | 56.2 | 100% | ok | 29.30 | 78.9 |
| psf/requests | external public GitHub | 118 | 37 | 709 | 0 | 0 | 50 | 52.3 | 91% | ok | 10.14 | 72.2 |

Exact peak memory and timing values are in `docs/evaluation_results.json`.

## Controlled fixture verification

All expected values matched the actual extraction for the three fixtures:

- **sample-python:** 8 analyzed files, 24 symbols, 4 routes, 3 dependencies. Detected classes
  `Task`, `TaskService`, `MemoryRepository`; functions include `format_due_date`, `parse_priority`;
  routes are the four FastAPI decorators in `app/main.py`; dependencies come from `requirements.txt`.
- **sample-javascript:** 4 analyzed files, 9 symbols, 4 routes, 2 dependencies. Detected `Inventory`
  and its methods, arrow/function expressions with JSDoc, four Express routes, and `express`/`jest`
  from `package.json`.
- **sample-java:** 5 analyzed files, 16 symbols, 3 routes, 2 dependencies. Detected classes and
  inheritance (`OrderService` extends `BaseService`), Javadoc parameters, three Spring routes and the
  two Maven dependencies.

## Interpretation of health scores

- **sample-python (79.3):** documented classes and services, but several public functions lack
  docstrings or parameter descriptions. All six metrics are measured.
- **sample-javascript (66.9):** documented methods on `Inventory`, but undocumented helper
  `legacyFormatter` and missing environment variable documentation reduce the score.
- **sample-java (74.2):** well-documented service methods; undocumented accessors and constructor
  reduce symbol coverage; no configuration variables were detected, so that metric is not applicable
  and its weight is redistributed.
- **Auto Documenter (56.2):** large codebase with many undocumented private-facing helpers and
  partial docstring coverage. The analysis includes the application packages, examples and legacy
  folders that are not excluded by default. 217 of 404 discovered files are supported languages;
  the rest are assets, configuration, documentation, tests without supported extensions, and the
  legacy v1 code kept for reference.
- **psf/requests (52.3):** 37 of 118 files are Python source files (the rest are docs, tests and
  metadata). Many public functions have docstrings but parameter sections are inconsistent, which
  lowers the parameter/return metric. No route decorators or supported root manifest were detected
  (requests declares dependencies in `setup.py`, which is not a supported manifest), so those
  metrics are not applicable or zero.

## Known limitations of this evaluation

- The fixtures are small and designed to test extraction; they are not representative of large
  production codebases.
- Memory measurement covers the Python process with `tracemalloc`; it excludes MkDocs child process
  memory and Node build memory.
- The external repository reflects one revision at evaluation time.
- A successful MkDocs strict build shows that links and configuration are valid. It does not show
  that the documentation is semantically complete or accurate.
- Health scores measure documentation completeness only, not code quality, correctness or security.
