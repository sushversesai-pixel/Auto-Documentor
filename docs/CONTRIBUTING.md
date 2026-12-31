# Contributing

See the repository [CONTRIBUTING.md](https://github.com/sushversesai-pixel/Auto-Documentor/blob/main/CONTRIBUTING.md)
for the full guide.

## Quick version

1. Create a feature branch.
2. Make focused changes that follow the existing structure: analysis in `backend/app/analyzers`, generation
   in `backend/app/generators`, API in `backend/app/api`, frontend in `frontend/src`.
3. Add or update tests. Run backend tests, frontend tests, lint and the production build.
4. Keep security rules: never execute imported code, never load repository MkDocs configuration, always
   validate paths and inputs, never commit secrets.
5. Update documentation when behavior changes.
6. Open a pull request with a clear summary and test results.

## Development commands

```bash
backend/venv/bin/python -m pytest --cov=app --cov=cli
cd frontend && npm run typecheck && npm run lint && npm test && npm run build
cd .. && npm run test:e2e
backend/venv/bin/python -m ruff check backend/app backend/tests cli scripts
backend/venv/bin/python -m bandit -r backend/app cli -c pyproject.toml
mkdocs build --strict
```
