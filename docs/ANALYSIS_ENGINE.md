# Analysis engine

The analysis engine turns a repository directory into a structured result. It treats all files as
untrusted data. It never imports, compiles or executes repository code.

## File discovery and filtering

- Files are walked without following symlinks.
- Excluded directories: `.git`, `node_modules`, `venv`, `.venv`, `__pycache__`, `dist`, `build`, `out`,
  `target`, `.next`, `coverage`, caches, `vendor`, `site`, `generated-docs`, `bin`, `obj` and similar.
- Hidden directories are excluded except `.github`.
- Binary file suffixes are skipped. Files containing NUL bytes in the first 2 KB are skipped.
- Sensitive files are never analyzed: `.env*`, private keys and certificates (`.pem`, `.key`, `.p12`,
  `.pfx`, `.jks`, `.keystore`, `.kdbx`), `id_rsa*`, `id_ed25519*`, credentials and secrets files,
  `.npmrc`, `.pypirc`, `netrc`, `service-account*`.
- Extra exclusions can be configured per import (safe relative names only).
- Limits: 1 MB per file, 4000 files, 80 MB total, 1500 ZIP entries, 60 s analysis budget (configurable),
  500 symbols per file. When a limit is reached the rest is skipped and a warning is added.

## Secret redaction

Before any docstring or excerpt is stored, secret-like values are replaced with `[REDACTED]`. Patterns
include private key blocks, AWS access keys, GitHub tokens, OpenAI-style keys, Slack tokens, Google API
keys, bearer tokens, `password=...`/`api_key=...` assignments and URLs with embedded credentials. Files
where redaction happened are counted and reported.

## Python analyzer

Uses the standard library `ast` module:

- Modules, docstrings, imports (`import` and `from ... import`, including relative imports).
- Classes: name, bases, decorators, line range, docstring, methods.
- Functions and methods: name, qualified name, parameters (type annotations and defaults, `self`/`cls`
  skipped for methods), return annotation, async flag, decorators, line range, docstring.
- Visibility: names starting with `_` are private; dunder methods are not public API.
- FastAPI and Flask route extraction from decorators (`@app.get`, `@router.post`, `@app.route` with
  `methods=[...]`, websocket).
- Environment variable reads: `os.getenv("X")`, `os.environ.get("X")`, `os.environ["X"]`.
- Entry point detection for `if __name__ == "__main__"`.
- Syntax errors are recorded per file as `parse_status: error` with the line and message. Other files
  are still analyzed.

## JavaScript and TypeScript analyzer

Pattern-based static analysis:

- `import ... from '...'`, `require('...')`, dynamic `import('...')`.
- Classes with optional `extends`.
- Functions, arrow function constants and function expression constants; class methods with brace
  matching for line ranges.
- Parameters with optional TypeScript types and defaults; return type when annotated.
- JSDoc blocks: description, `@param name`, `@returns`.
- Express-style routes: `app.get('/path')`, `router.post('/path')`, and similar.
- Environment reads: `process.env.NAME` and `process.env['NAME']`.
- Entry points: `require.main === module`, `import.meta.main`, `app.listen(`.

Limitations: this is not a full parser. Complex syntax, decorators, nested functions, object-literal
methods and dynamic code can be missed. Results are marked as static analysis.

## Java analyzer

Pattern-based static analysis:

- `package` and `import` declarations.
- Classes, interfaces, enum and record declarations with `extends` and `implements` (generic arguments
  removed from base names).
- Methods with access modifiers, return type, parameters, brace-matched line ranges and Javadoc
  (`@param`, `@return`).
- Spring route annotations: `@GetMapping`, `@PostMapping`, `@PutMapping`, `@DeleteMapping`,
  `@PatchMapping`, `@RequestMapping`.
- Private methods are not public API.

## Dependency manifests

| Manifest | Extracted data |
| --- | --- |
| `requirements.txt` | Package name, version specifier, manager `pip`. |
| `pyproject.toml` | `[project].dependencies`, optional dependency groups, Poetry dependencies. |
| `package.json` | `dependencies`, `devDependencies`, `peerDependencies`. |
| `pom.xml` | `groupId:artifactId`, version, scope; parsed with defusedxml. |
| `build.gradle`, `build.gradle.kts` | `implementation`, `api`, `compile`, runtime-only and test dependency lines. |

## Repository metadata

- README files, license files and contribution files are read (redacted, bounded) to detect existing
  documentation sections and copy README code blocks as labelled usage examples.
- Test files are detected by common directory and file name patterns.
- The analysis result is stored as JSON and includes file paths, languages, SHA-256 hashes, line counts,
  symbols, routes, dependencies, configuration variables, entry points, warnings, excluded counts and
  statistics.

## What static analysis cannot do

- It does not observe runtime behavior, middleware, dependency injection or dynamic registration.
- It does not verify that documentation text is semantically correct.
- It does not resolve dependencies over the network.
- Unsupported languages are listed as discovered files with limited support only.
