# Getting started

## Requirements

- Python 3.11 or newer
- Node.js 22 or newer (only to build the frontend)
- Git (for public GitHub imports and clones)

## Install from source

=== "Windows PowerShell"

    ```powershell
    git clone https://github.com/sushversesai-pixel/Auto-Documentor.git
    cd Auto-Documentor
    python -m venv backend\venv
    backend\venv\Scripts\python.exe -m pip install --upgrade pip
    backend\venv\Scripts\python.exe -m pip install -r requirements.lock
    backend\venv\Scripts\python.exe -m pip install -e . --no-deps
    cd frontend
    npm ci
    npm run build
    cd ..
    ```

=== "Linux and macOS"

    ```bash
    git clone https://github.com/sushversesai-pixel/Auto-Documentor.git
    cd Auto-Documentor
    python3 -m venv backend/venv
    backend/venv/bin/python -m pip install --upgrade pip
    backend/venv/bin/python -m pip install -r requirements.lock
    backend/venv/bin/python -m pip install -e . --no-deps
    cd frontend
    npm ci
    npm run build
    cd ..
    ```

## Run the web application

=== "Windows PowerShell"

    ```powershell
    backend\venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
    ```

=== "Linux and macOS"

    ```bash
    backend/venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
    ```

Open <http://127.0.0.1:8000>. The FastAPI backend serves the built frontend from `frontend/dist`.

For frontend development, run the Vite dev server on port 5173. It proxies `/api` to port 8000:

```bash
cd frontend
npm run dev
```

## Run with Docker

```bash
docker compose up --build -d
```

Open <http://127.0.0.1:8000>. See [Deployment](DEPLOYMENT.md) for environment variables and the demo mode.

## First steps in the web application

1. Open the dashboard and select **Sample project**, or import a public GitHub repository.
2. Wait for the job to finish. The project overview shows extracted counts, dependencies, warnings and documentation health.
3. Open **Documentation** to preview pages, search, edit pages and regenerate.
4. Open **Architecture** for Mermaid diagrams and **Health** for the score breakdown and recommendations.

## First steps with the CLI

```bash
autodoc --version
autodoc init .
autodoc analyze .
autodoc generate .
autodoc check . --min-score 70
autodoc build .
```

On Windows, if the `autodoc` command is not on PATH, use the virtual environment script directly:
`backend\venv\Scripts\autodoc.exe --version`.

See the [CLI reference](CLI_GUIDE.md) for all commands and exit codes.
