"""HTTP entry point for the Task Manager sample application."""
import os

from app.config import load_settings
from app.services.tasks import TaskService, format_due_date
from app.storage.repository import MemoryRepository

try:  # Keep the sample importable even when FastAPI is not installed locally.
    from fastapi import FastAPI
except Exception:  # pragma: no cover
    FastAPI = None

app = FastAPI() if FastAPI else None
settings = load_settings()
service = TaskService(MemoryRepository(settings["max_items"]))


if app is not None:
    @app.get("/tasks")
    def list_tasks():
        """List all tasks."""
        return [{"title": task.title, "due": format_due_date(task.due)} for task in service.list_tasks()]

    @app.post("/tasks")
    def create_task(title: str, priority: str = "normal"):
        """Create a new task."""
        task = service.create_task(title, priority)
        return {"title": task.title, "priority": task.priority}

    @app.get("/tasks/{task_id}")
    def get_task(task_id: str):
        task = service.get_task(task_id)
        return {"title": task.title} if task else {}

    @app.delete("/tasks/{task_id}")
    def delete_task(task_id: str):
        """Delete one task."""
        return {"deleted": bool(service.delete_task(task_id))}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("TASKS_PORT", "8000")))
