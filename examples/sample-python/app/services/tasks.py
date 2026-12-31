"""Task model and task service logic."""
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from app.storage.repository import MemoryRepository


@dataclass
class Task:
    """A single task with a title, priority and optional due date."""

    title: str
    priority: str = "normal"
    due: Optional[date] = None
    done: bool = False
    tags: list = field(default_factory=list)


class TaskService:
    """Create, update and query tasks through a repository."""

    def __init__(self, repository):
        self.repository = repository

    def create_task(self, title, priority="normal"):
        """Create and store a new task.

        Args:
            title: Short description of the task.
            priority: Priority level, for example low, normal or high.

        Returns:
            The created task.
        """
        task = Task(title=title, priority=priority)
        self.repository.add(title, task)
        return task

    def delete_task(self, title):
        return self.repository.delete(title)

    def get_task(self, title):
        """Return a task by title."""
        return self.repository.get(title)

    def list_tasks(self):
        """Return every stored task.

        Returns:
            A list of tasks.
        """
        return self.repository.list_all()


def format_due_date(due):
    """Format a due date for display.

    Args:
        due: Date to format, or None.

    Returns:
        An ISO date string, or an empty string when no date is given.
    """
    return due.isoformat() if due else ""


def parse_priority(priority):
    value = (priority or "normal").strip().lower()
    if value not in {"low", "normal", "high"}:
        return "normal"
    return value


def _internal_helper(value):
    return value.strip() if isinstance(value, str) else value
