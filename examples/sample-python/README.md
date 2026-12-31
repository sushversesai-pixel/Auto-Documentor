# Task Manager (Sample Python Project)

A small task management service used as a bundled sample for Auto Documenter.

## Installation

```bash
pip install -r requirements.txt
```

## Usage

```bash
python -m app.main
```

## Configuration

| Variable | Description |
| --- | --- |
| `TASKS_DB_PATH` | Path to the SQLite database file. |
| `TASKS_DEBUG` | Enable debug logging when set to `true`. |
| `TASKS_MAX_ITEMS` | Maximum number of tasks kept in the repository. |

## Project structure

- `app/main.py` — HTTP routes and entry point
- `app/services/tasks.py` — task model and service logic
- `app/storage/repository.py` — in-memory storage
- `app/config.py` — configuration loading

## License

MIT
