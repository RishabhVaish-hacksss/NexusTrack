"""
Node-based FIFO Queue (`SyncQueue`) for scheduling and sequentially executing
live API sync jobs for connected game accounts.
"""

from typing import Any, Callable, Optional


class SyncJob:
    """Represents a single game-API fetch task queued for execution."""

    __slots__ = ("game_key", "identifier")

    def __init__(self, game_key: str, identifier: str) -> None:
        self.game_key = game_key
        self.identifier = identifier


class QueueNode:
    """Singly-linked list node for the FIFO SyncQueue."""

    __slots__ = ("data", "next")

    def __init__(self, data: Any, next_node: Optional["QueueNode"] = None) -> None:
        self.data = data
        self.next = next_node


class SyncQueue:
    """
    Node-based FIFO Queue managing sequential live API fetch jobs.
    """

    def __init__(self) -> None:
        self._front: Optional[QueueNode] = None
        self._rear: Optional[QueueNode] = None
        self._count: int = 0

    def is_empty(self) -> bool:
        """Check whether the queue is empty."""
        return self._front is None

    def size(self) -> int:
        """Return the number of queued jobs."""
        return self._count

    def enqueue(self, item: Any) -> None:
        """Insert a job at the rear of the queue."""
        node = QueueNode(item)
        if self._rear is None:
            self._front = node
            self._rear = node
        else:
            self._rear.next = node
            self._rear = node
        self._count += 1

    def dequeue(self) -> Any:
        """Remove and return the job at the front of the queue."""
        if self.is_empty():
            raise IndexError("Cannot dequeue from an empty SyncQueue.")
        node = self._front
        assert node is not None
        self._front = node.next
        if self._front is None:
            self._rear = None
        self._count -= 1
        return node.data

    def peek(self) -> Any:
        """Inspect the front job without removing it."""
        if self.is_empty():
            raise IndexError("Cannot peek into an empty SyncQueue.")
        assert self._front is not None
        return self._front.data

    def reverse_recursive(self) -> None:
        """Reverse the order of elements in the queue recursively."""
        if self.is_empty():
            return
        front_item = self.dequeue()
        self.reverse_recursive()
        self.enqueue(front_item)

    def to_list(self) -> list[Any]:
        """Return queued items from front to rear without mutating the queue."""
        items: list[Any] = []
        current = self._front
        while current is not None:
            items.append(current.data)
            current = current.next
        return items

    def execute_all(self, worker_fn: Callable[[Any], Any]) -> list[Any]:
        """Drain the queue in FIFO order, executing `worker_fn` on each job."""
        results: list[Any] = []
        while not self.is_empty():
            job = self.dequeue()
            results.append(worker_fn(job))
        return results
