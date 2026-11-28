"""
Unit V - Priority Queue & 0-Indexed Max-Heap for Global Anonymous Leaderboard.

STRICT RULE COMPLIANCE:
    Zero usage of `heapq`, `.sort()`, or `sorted()` anywhere in this module.
    All ranking, top-K extraction, k-th largest queries, and global rank
    calculations use the custom 0-indexed binary Max-Heap (`_heapify_up` and
    `_heapify_down`).

Complexity Summary (n = number of players in heap):
    insert(entry):
        Time:  Omega(1), Theta(log n) avg, O(log n) worst
        Space: Omega(1), Theta(1), O(1)
    extract_max():
        Time:  Omega(1), Theta(log n), O(log n)
        Space: Omega(1), Theta(1), O(1)
    peek_max() / size() / is_empty():
        Time:  Omega(1), Theta(1), O(1)
        Space: Omega(1), Theta(1), O(1)
    _heapify_up(idx) / _heapify_down(idx):
        Time:  Omega(1), Theta(log n), O(log n)
        Space: Omega(1), Theta(1), O(1) (iterative loops)
    get_top_k(k):
        Time:  Omega(k log n), Theta(n + k log n), O(n + k log n)
        Space: Omega(n), Theta(n), O(n) (non-destructive heap copy)
    get_kth_largest(k):
        Time:  Omega(k log n), Theta(n + k log n), O(n + k log n)
        Space: Omega(n), Theta(n), O(n)
"""

from typing import Any, Optional


class LeaderboardEntry:
    """Represents a single anonymous player in the Max-Heap."""

    __slots__ = ("alias", "mastery_score", "rank_tier", "games_connected", "win_rate")

    def __init__(
        self,
        alias: str,
        mastery_score: float,
        rank_tier: str,
        games_connected: list[str],
        win_rate: float = 0.0,
    ) -> None:
        self.alias = alias
        self.mastery_score = float(mastery_score)
        self.rank_tier = rank_tier
        self.games_connected = list(games_connected)
        self.win_rate = float(win_rate)

    def _key(self) -> tuple[float, float, str]:
        """Deterministic comparison key so ties break cleanly."""
        return (self.mastery_score, self.win_rate, self.alias)

    def __gt__(self, other: "LeaderboardEntry") -> bool:
        return self._key() > other._key()

    def __lt__(self, other: "LeaderboardEntry") -> bool:
        return self._key() < other._key()

    def to_payload(self, rank: Optional[int] = None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "alias": self.alias,
            "mastery_score": round(self.mastery_score, 1),
            "rank_tier": self.rank_tier,
            "games_connected": self.games_connected,
            "win_rate": round(self.win_rate, 1),
        }
        if rank is not None:
            payload["rank"] = rank
        return payload


class MaxHeap:
    """
    Custom 0-indexed array Max-Heap prioritizing players by Mastery Score.
    """

    def __init__(self) -> None:
        self._heap: list[LeaderboardEntry] = []

    def size(self) -> int:
        """Return total number of entries in the heap."""
        return len(self._heap)

    def is_empty(self) -> bool:
        """Return True if the heap has no elements."""
        return len(self._heap) == 0

    def peek_max(self) -> Optional[LeaderboardEntry]:
        """Return the highest-scoring player without removing them."""
        if self.is_empty():
            return None
        return self._heap[0]

    def insert(self, entry: LeaderboardEntry) -> None:
        """Insert a player entry and restore max-heap property via `_heapify_up`."""
        self._heap.append(entry)
        self._heapify_up(len(self._heap) - 1)

    def extract_max(self) -> LeaderboardEntry:
        """Remove and return the maximum-scoring player via `_heapify_down`."""
        if self.is_empty():
            raise IndexError("Cannot extract_max from an empty MaxHeap.")
        top = self._heap[0]
        last = self._heap.pop()
        if not self.is_empty():
            self._heap[0] = last
            self._heapify_down(0)
        return top

    def _heapify_up(self, idx: int) -> None:
        """Sift element at `idx` upward until heap property holds."""
        while idx > 0:
            parent_idx = (idx - 1) // 2
            if self._heap[idx] > self._heap[parent_idx]:
                self._heap[idx], self._heap[parent_idx] = (
                    self._heap[parent_idx],
                    self._heap[idx],
                )
                idx = parent_idx
            else:
                break

    def _heapify_down(self, idx: int) -> None:
        """Sift element at `idx` downward until heap property holds."""
        n = len(self._heap)
        while True:
            largest = idx
            left = 2 * idx + 1
            right = 2 * idx + 2

            if left < n and self._heap[left] > self._heap[largest]:
                largest = left
            if right < n and self._heap[right] > self._heap[largest]:
                largest = right

            if largest != idx:
                self._heap[idx], self._heap[largest] = (
                    self._heap[largest],
                    self._heap[idx],
                )
                idx = largest
            else:
                break

    def _clone(self) -> "MaxHeap":
        cloned = MaxHeap()
        cloned._heap = self._heap.copy()
        return cloned

    def get_top_k(self, k: int) -> list[LeaderboardEntry]:
        """
        Return the top `k` players in descending order using repeated `extract_max()`
        on a cloned heap (non-destructive, zero built-in sorting).
        """
        if k <= 0 or self.is_empty():
            return []
        temp_heap = self._clone()
        limit = min(k, temp_heap.size())
        top_players: list[LeaderboardEntry] = []
        for _ in range(limit):
            top_players.append(temp_heap.extract_max())
        return top_players

    def get_kth_largest(self, k: int) -> Optional[LeaderboardEntry]:
        """Return the k-th highest-scoring player (1-indexed), or None if out of range."""
        if k <= 0 or k > self.size():
            return None
        temp_heap = self._clone()
        result: Optional[LeaderboardEntry] = None
        for _ in range(k):
            result = temp_heap.extract_max()
        return result

    def get_rank_and_percentile(self, alias: str) -> tuple[Optional[int], float, int]:
        """
        Determine a player's global 1-based rank and top-percentile using
        sequential heap extractions.
        Returns `(rank, percentile, total_players)` or `(None, 0.0, total_players)`
        if the alias is not found in the heap.
        """
        total = self.size()
        if total == 0:
            return (None, 0.0, 0)

        temp_heap = self._clone()
        rank = 1
        found_rank: Optional[int] = None
        while not temp_heap.is_empty():
            entry = temp_heap.extract_max()
            if entry.alias.lower() == alias.lower():
                found_rank = rank
                break
            rank += 1

        if found_rank is None:
            return (None, 0.0, total)

        percentile = round(((total - found_rank + 1) / total) * 100.0, 1)
        return (found_rank, percentile, total)
