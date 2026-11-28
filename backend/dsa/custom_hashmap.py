"""
Unit III - Custom HashMap / HashTable with Polynomial Rolling Hash & Separate Chaining.

STRICT RULE COMPLIANCE:
    Zero usage of Python's built-in `dict` inside `CustomHashMap`.
    Uses an explicit bucket array of linked lists (`HashNode`) and dynamic
    rehashing whenever load factor (size / capacity) exceeds 0.75.

Complexity Summary (n = stored entries, m = bucket capacity, alpha = n/m):
    _hash(key) (k = key length):
        Time:  Omega(k), Theta(k), O(k)
        Space: Omega(1), Theta(1), O(1)
    put(key, value):
        Time:  Omega(1), Theta(1 + alpha) amortized, O(n) worst-case (collision/resize)
        Space: Omega(1) amortized, O(m_new + n) on resize
    get(key) / contains(key) / remove(key):
        Time:  Omega(1), Theta(1 + alpha), O(n) worst-case
        Space: Omega(1), Theta(1), O(1)
    items() / keys() / values():
        Time:  Omega(m + n), Theta(m + n), O(m + n)
        Space: Omega(n), Theta(n), O(n)
"""

from typing import Any, Optional


class ModeStats:
    """Structured analytics record for a specific game & mode stored in CustomHashMap."""

    __slots__ = (
        "game",
        "mode_name",
        "mode_key",
        "wins",
        "losses",
        "draws",
        "total_matches",
        "playtime_minutes",
        "win_rate",
        "rating",
        "mastery_pct",
    )

    def __init__(
        self,
        game: str,
        mode_name: str,
        mode_key: str,
        wins: int = 0,
        losses: int = 0,
        draws: int = 0,
        total_matches: int = 0,
        playtime_minutes: float = 0.0,
        win_rate: float = 0.0,
        rating: int = 0,
        mastery_pct: float = 0.0,
    ) -> None:
        self.game = game
        self.mode_name = mode_name
        self.mode_key = mode_key
        self.wins = wins
        self.losses = losses
        self.draws = draws
        self.total_matches = total_matches
        self.playtime_minutes = playtime_minutes
        self.win_rate = win_rate
        self.rating = rating
        self.mastery_pct = mastery_pct

    def to_payload(self) -> dict[str, Any]:
        """Serialize ModeStats at the FastAPI JSON boundary."""
        return {
            "game": self.game,
            "mode_name": self.mode_name,
            "mode_key": self.mode_key,
            "wins": self.wins,
            "losses": self.losses,
            "draws": self.draws,
            "total_matches": self.total_matches,
            "playtime_minutes": round(self.playtime_minutes, 1),
            "win_rate": round(self.win_rate, 1),
            "rating": self.rating,
            "mastery_pct": round(self.mastery_pct, 1),
        }


class HashNode:
    """Linked-list node used for separate chaining collision resolution."""

    __slots__ = ("key", "value", "next")

    def __init__(self, key: str, value: Any, next_node: Optional["HashNode"] = None) -> None:
        self.key = key
        self.value = value
        self.next = next_node


class CustomHashMap:
    """
    Pure Python HashMap built with Separate Chaining and Polynomial Rolling Hash.
    """

    _LOAD_FACTOR_THRESHOLD = 0.75
    _HASH_BASE = 131

    def __init__(self, initial_capacity: int = 17) -> None:
        self._capacity: int = max(7, initial_capacity)
        self._buckets: list[Optional[HashNode]] = [None] * self._capacity
        self._size: int = 0

    def _hash(self, key: str, capacity: Optional[int] = None) -> int:
        """
        Compute bucket index using a polynomial rolling hash function:
            H(s) = (sum_{i=0}^{k-1} ord(s[i]) * base^(k-1-i)) mod capacity
        """
        cap = capacity if capacity is not None else self._capacity
        hash_val = 0
        key_str = str(key)
        for ch in key_str:
            hash_val = (hash_val * self._HASH_BASE + ord(ch)) % cap
        return hash_val

    def _is_prime(self, n: int) -> bool:
        if n < 2:
            return False
        if n == 2:
            return True
        if n % 2 == 0:
            return False
        factor = 3
        while factor * factor <= n:
            if n % factor == 0:
                return False
            factor += 2
        return True

    def _next_prime(self, start: int) -> int:
        candidate = start if start % 2 == 1 else start + 1
        while not self._is_prime(candidate):
            candidate += 2
        return candidate

    def _rehash(self) -> None:
        """Double bucket capacity (to next prime) and redistribute all nodes."""
        new_capacity = self._next_prime(self._capacity * 2)
        new_buckets: list[Optional[HashNode]] = [None] * new_capacity
        for head in self._buckets:
            current = head
            while current is not None:
                next_node = current.next
                new_idx = self._hash(current.key, new_capacity)
                current.next = new_buckets[new_idx]
                new_buckets[new_idx] = current
                current = next_node
        self._capacity = new_capacity
        self._buckets = new_buckets

    def load_factor(self) -> float:
        """Current ratio of stored entries to bucket capacity."""
        return self._size / self._capacity

    def size(self) -> int:
        """Return total number of key-value pairs stored."""
        return self._size

    def put(self, key: str, value: Any) -> None:
        """
        Insert or update a key-value entry in the hash table.
        Updates existing keys in-place before checking load factor; triggers
        dynamic rehashing on new insertions when load factor exceeds 0.75.
        """
        idx = self._hash(key)
        current = self._buckets[idx]
        while current is not None:
            if current.key == key:
                current.value = value
                return
            current = current.next

        if (self._size + 1) / self._capacity > self._LOAD_FACTOR_THRESHOLD:
            self._rehash()
            idx = self._hash(key)

        new_node = HashNode(key, value, self._buckets[idx])
        self._buckets[idx] = new_node
        self._size += 1

    def get(self, key: str, default: Any = None) -> Any:
        """Retrieve the value associated with `key`, or `default` if absent."""
        idx = self._hash(key)
        current = self._buckets[idx]
        while current is not None:
            if current.key == key:
                return current.value
            current = current.next
        return default

    def contains(self, key: str) -> bool:
        """Return True if `key` exists in the hash table."""
        idx = self._hash(key)
        current = self._buckets[idx]
        while current is not None:
            if current.key == key:
                return True
            current = current.next
        return False

    def remove(self, key: str) -> bool:
        """Delete `key` if present. Returns True if removed, False otherwise."""
        idx = self._hash(key)
        current = self._buckets[idx]
        prev: Optional[HashNode] = None
        while current is not None:
            if current.key == key:
                if prev is None:
                    self._buckets[idx] = current.next
                else:
                    prev.next = current.next
                self._size -= 1
                return True
            prev = current
            current = current.next
        return False

    def items(self) -> list[tuple[str, Any]]:
        """Return all `(key, value)` pairs across all buckets."""
        result: list[tuple[str, Any]] = []
        for head in self._buckets:
            current = head
            while current is not None:
                result.append((current.key, current.value))
                current = current.next
        return result

    def keys(self) -> list[str]:
        """Return all keys currently stored in the hash table."""
        result: list[str] = []
        for head in self._buckets:
            current = head
            while current is not None:
                result.append(current.key)
                current = current.next
        return result

    def values(self) -> list[Any]:
        """Return all values currently stored in the hash table."""
        result: list[Any] = []
        for head in self._buckets:
            current = head
            while current is not None:
                result.append(current.value)
                current = current.next
        return result
