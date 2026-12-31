"""Application configuration loaded from environment variables."""
import os

DEFAULT_DB_PATH = "tasks.db"
DEFAULT_PRIORITY = "normal"


def load_settings():
    """Load settings from the environment.

    Returns:
        A dictionary with database path, debug flag and item limit.
    """
    return {
        "db_path": os.getenv("TASKS_DB_PATH", DEFAULT_DB_PATH),
        "debug": os.getenv("TASKS_DEBUG", "false").lower() == "true",
        "max_items": int(os.getenv("TASKS_MAX_ITEMS", "1000")),
    }
