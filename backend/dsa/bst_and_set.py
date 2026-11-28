"""
Unit IV - Binary Search Tree (BadgeBST) & Custom HashSet (CustomHashSet).

1. `BadgeBST`:
   Stores Mastery Score rank tiers in a Binary Search Tree:
   (0: Bronze Rookie, 400: Silver Striker, 900: Gold Tactician,
    1600: Diamond Vanguard, 2600: Ascendant Master, 4000: Nexus Legend).
   Supports `insert`, `is_valid_bst`, `inorder_traversal`, and `find_rank_and_next`.

2. `CustomHashSet`:
   Bucket-based HashSet using polynomial rolling hash and separate chaining
   (NO built-in Python `set` or `dict`) to store unique unlocked Achievement Badges.

Complexity Summary:
    BadgeBST (n = tier nodes, h = height):
        insert():
            Time:  Omega(log n), Theta(log n) balanced, O(h) = O(n) skewed
            Space: O(h) recursion stack
        is_valid_bst():
            Time:  Omega(n), Theta(n), O(n)
            Space: O(h)
        inorder_traversal():
            Time:  Omega(n), Theta(n), O(n)
            Space: O(n)
        find_rank_and_next(score):
            Time:  Omega(1), Theta(log n), O(h)
            Space: O(1) iterative

    CustomHashSet (n = items, m = capacity, alpha = n/m):
        add() / contains() / remove():
            Time:  Omega(1), Theta(1 + alpha) amortized, O(n)
            Space: O(1) amortized, O(m_new + n) on rehash
        to_list():
            Time:  Omega(m + n), Theta(m + n), O(m + n)
            Space: O(n)
"""

import math
from typing import Any, Optional


class BSTNode:
    """Binary Search Tree node representing a rank tier threshold."""

    __slots__ = ("threshold", "tier_name", "color_hex", "left", "right")

    def __init__(
        self,
        threshold: int,
        tier_name: str,
        color_hex: str = "#94a3b8",
    ) -> None:
        self.threshold = threshold
        self.tier_name = tier_name
        self.color_hex = color_hex
        self.left: Optional["BSTNode"] = None
        self.right: Optional["BSTNode"] = None


class BadgeBST:
    """
    Binary Search Tree mapping Mastery Score thresholds to Rank Badges.
    """

    DEFAULT_TIERS = [
        (1600, "Diamond Vanguard", "#38bdf8"),
        (400, "Silver Striker", "#cbd5e1"),
        (2600, "Ascendant Master", "#a855f7"),
        (0, "Bronze Rookie", "#d97706"),
        (900, "Gold Tactician", "#facc15"),
        (4000, "Nexus Legend", "#22d3ee"),
    ]

    def __init__(self, preload_defaults: bool = True) -> None:
        self.root: Optional[BSTNode] = None
        if preload_defaults:
            for threshold, name, color in self.DEFAULT_TIERS:
                self.insert(threshold, name, color)

    def insert(self, threshold: int, tier_name: str, color_hex: str = "#94a3b8") -> None:
        """Insert a rank tier into the BST ordered by `threshold`."""
        self.root = self._insert_recursive(self.root, threshold, tier_name, color_hex)

    def _insert_recursive(
        self,
        node: Optional[BSTNode],
        threshold: int,
        tier_name: str,
        color_hex: str,
    ) -> BSTNode:
        if node is None:
            return BSTNode(threshold, tier_name, color_hex)
        if threshold < node.threshold:
            node.left = self._insert_recursive(node.left, threshold, tier_name, color_hex)
        elif threshold > node.threshold:
            node.right = self._insert_recursive(node.right, threshold, tier_name, color_hex)
        else:
            node.tier_name = tier_name
            node.color_hex = color_hex
        return node

    def is_valid_bst(self) -> bool:
        """Verify the strict BST invariant across the entire tree."""
        return self._validate(self.root, -math.inf, math.inf)

    def _validate(self, node: Optional[BSTNode], min_val: float, max_val: float) -> bool:
        if node is None:
            return True
        if not (min_val < node.threshold < max_val):
            return False
        return self._validate(node.left, min_val, node.threshold) and self._validate(
            node.right, node.threshold, max_val
        )

    def inorder_traversal(self) -> list[tuple[int, str, str]]:
        """Return sorted list of `(threshold, tier_name, color_hex)` tuples."""
        result: list[tuple[int, str, str]] = []
        self._inorder(self.root, result)
        return result

    def _inorder(self, node: Optional[BSTNode], acc: list[tuple[int, str, str]]) -> None:
        if node is None:
            return
        self._inorder(node.left, acc)
        acc.append((node.threshold, node.tier_name, node.color_hex))
        self._inorder(node.right, acc)

    def find_rank_and_next(self, score: float) -> dict[str, Any]:
        """
        Locate the current tier (floor <= score) and the next tier (ceiling > score)
        using binary search tree traversal.
        """
        current_tier: Optional[BSTNode] = None
        next_tier: Optional[BSTNode] = None

        node = self.root
        while node is not None:
            if score >= node.threshold:
                current_tier = node
                node = node.right
            else:
                next_tier = node
                node = node.left

        if current_tier is None:
            current_tier = BSTNode(0, "Bronze Rookie", "#d97706")

        if next_tier is None:
            return {
                "current_tier": current_tier.tier_name,
                "current_threshold": current_tier.threshold,
                "color_hex": current_tier.color_hex,
                "next_tier": None,
                "next_threshold": None,
                "points_to_next": 0,
                "progress_pct": 100.0,
            }

        span = max(1, next_tier.threshold - current_tier.threshold)
        gained = max(0.0, score - current_tier.threshold)
        progress_pct = min(100.0, round((gained / span) * 100.0, 1))
        points_to_next = max(0, int(math.ceil(next_tier.threshold - score)))

        return {
            "current_tier": current_tier.tier_name,
            "current_threshold": current_tier.threshold,
            "color_hex": current_tier.color_hex,
            "next_tier": next_tier.tier_name,
            "next_threshold": next_tier.threshold,
            "points_to_next": points_to_next,
            "progress_pct": progress_pct,
        }


class SetNode:
    """Linked-list node for CustomHashSet separate chaining."""

    __slots__ = ("value", "next")

    def __init__(self, value: str, next_node: Optional["SetNode"] = None) -> None:
        self.value = value
        self.next = next_node


class CustomHashSet:
    """
    Pure Python HashSet (NO built-in `set` or `dict`) storing unique achievement badges.
    """

    _LOAD_FACTOR_THRESHOLD = 0.75
    _HASH_BASE = 131

    def __init__(self, initial_capacity: int = 17) -> None:
        self._capacity: int = max(7, initial_capacity)
        self._buckets: list[Optional[SetNode]] = [None] * self._capacity
        self._size: int = 0

    def _hash(self, value: str, capacity: Optional[int] = None) -> int:
        cap = capacity if capacity is not None else self._capacity
        hash_val = 0
        for ch in str(value):
            hash_val = (hash_val * self._HASH_BASE + ord(ch)) % cap
        return hash_val

    def _rehash(self) -> None:
        new_capacity = self._capacity * 2 + 1
        new_buckets: list[Optional[SetNode]] = [None] * new_capacity
        for head in self._buckets:
            current = head
            while current is not None:
                next_node = current.next
                new_idx = self._hash(current.value, new_capacity)
                current.next = new_buckets[new_idx]
                new_buckets[new_idx] = current
                current = next_node
        self._capacity = new_capacity
        self._buckets = new_buckets

    def size(self) -> int:
        """Return number of unique items in the set."""
        return self._size

    def contains(self, item: str) -> bool:
        """Check membership in average O(1) time."""
        idx = self._hash(item)
        current = self._buckets[idx]
        while current is not None:
            if current.value == item:
                return True
            current = current.next
        return False

    def add(self, item: str) -> bool:
        """
        Insert `item` if not already present.
        Returns True if newly added, False if duplicate.
        """
        if self.contains(item):
            return False
        if (self._size + 1) / self._capacity > self._LOAD_FACTOR_THRESHOLD:
            self._rehash()
        idx = self._hash(item)
        self._buckets[idx] = SetNode(item, self._buckets[idx])
        self._size += 1
        return True

    def remove(self, item: str) -> bool:
        """Remove `item` if present. Returns True if removed."""
        idx = self._hash(item)
        current = self._buckets[idx]
        prev: Optional[SetNode] = None
        while current is not None:
            if current.value == item:
                if prev is None:
                    self._buckets[idx] = current.next
                else:
                    prev.next = current.next
                self._size -= 1
                return True
            prev = current
            current = current.next
        return False

    def to_list(self) -> list[str]:
        """Return all unique items stored in the set."""
        result: list[str] = []
        for head in self._buckets:
            current = head
            while current is not None:
                result.append(current.value)
                current = current.next
        return result
