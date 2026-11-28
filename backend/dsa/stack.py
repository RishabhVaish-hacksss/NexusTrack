"""
Node-based LIFO Stack (`MatchStack`) for storing recent cross-game matches
with the most recent match on top.
"""

from typing import Any, Callable, Optional


class StackNode:
    """Singly-linked list node for the LIFO MatchStack."""

    __slots__ = ("data", "next")

    def __init__(self, data: Any, next_node: Optional["StackNode"] = None) -> None:
        self.data = data
        self.next = next_node


class MatchStack:
    """
    Node-based LIFO Stack storing recent matches across games.

    Most recently played match stays at the top (`self._top`).
    """

    def __init__(self) -> None:
        self._top: Optional[StackNode] = None
        self._count: int = 0

    def is_empty(self) -> bool:
        """Check whether the stack has zero elements."""
        return self._top is None

    def size(self) -> int:
        """Return the current number of items in the stack."""
        return self._count

    def push(self, item: Any) -> None:
        """Push a match record onto the top of the stack."""
        new_node = StackNode(item, self._top)
        self._top = new_node
        self._count += 1

    def pop(self) -> Any:
        """Remove and return the top match record from the stack."""
        if self.is_empty():
            raise IndexError("Cannot pop from an empty MatchStack.")
        node = self._top
        assert node is not None
        self._top = node.next
        self._count -= 1
        return node.data

    def peek(self) -> Any:
        """Return the top match record without removing it."""
        if self.is_empty():
            raise IndexError("Cannot peek into an empty MatchStack.")
        assert self._top is not None
        return self._top.data

    def to_list(self) -> list[Any]:
        """Return all items from top (most recent) to bottom without mutating the stack."""
        result: list[Any] = []
        current = self._top
        while current is not None:
            result.append(current.data)
            current = current.next
        return result

    def delete_middle(self) -> Optional[Any]:
        """Recursively delete and return the middle element of the stack."""
        if self._count == 0:
            return None
        mid_index = self._count // 2
        return self._delete_middle_recursive(0, mid_index)

    def _delete_middle_recursive(self, current_idx: int, mid_idx: int) -> Any:
        item = self.pop()
        if current_idx == mid_idx:
            return item
        removed = self._delete_middle_recursive(current_idx + 1, mid_idx)
        self.push(item)
        return removed

    def sort_stack(self, key_fn: Optional[Callable[[Any], Any]] = None) -> None:
        """Recursively order the stack so the element with the largest key sits on top."""
        if self._count <= 1:
            return
        extractor = key_fn if key_fn is not None else (lambda x: x)
        top_item = self.pop()
        self.sort_stack(extractor)
        self._sorted_insert(top_item, extractor)

    def _sorted_insert(self, item: Any, extractor: Callable[[Any], Any]) -> None:
        if self.is_empty() or extractor(item) >= extractor(self.peek()):
            self.push(item)
            return
        temp = self.pop()
        self._sorted_insert(item, extractor)
        self.push(temp)
