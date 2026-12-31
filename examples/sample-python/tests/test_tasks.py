"""Unit tests for the Task Manager sample."""
from app.services.tasks import TaskService, format_due_date, parse_priority
from app.storage.repository import MemoryRepository


def test_create_task():
    service = TaskService(MemoryRepository())
    task = service.create_task("Write docs", "high")
    assert task.title == "Write docs"
    assert task.priority == "high"


def test_format_due_date():
    assert format_due_date(None) == ""


def test_parse_priority_fallback():
    assert parse_priority("URGENT") == "normal"
