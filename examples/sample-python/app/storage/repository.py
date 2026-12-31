"""In-memory task repository used by the sample service."""


class MemoryRepository:
    """Store tasks in memory with a bounded size."""

    def __init__(self, max_items=1000):
        """Create a repository.

        Args:
            max_items: Maximum number of tasks to keep.
        """
        self._items = {}
        self._max_items = max_items

    def add(self, task_id, task):
        """Add a task.

        Args:
            task_id: Unique identifier of the task.
            task: Task data to store.
        """
        if len(self._items) >= self._max_items:
            raise ValueError("Repository is full")
        self._items[task_id] = task

    def get(self, task_id):
        """Return one task by identifier, or None."""
        return self._items.get(task_id)

    def delete(self, task_id):
        """Delete a task without returning anything."""
        return self._items.pop(task_id, None)

    def list_all(self):
        """Return all stored tasks.

        Returns:
            A list of stored task values.
        """
        return list(self._items.values())
