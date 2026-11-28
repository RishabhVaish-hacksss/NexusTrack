"""Unit tests for all 6 pure-Python custom DSA modules in backend/dsa/."""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from dsa import (
    BadgeBST,
    CustomHashMap,
    CustomHashSet,
    LeaderboardEntry,
    MatchStack,
    MaxHeap,
    ModeStats,
    SkillGraph,
    SyncJob,
    SyncQueue,
)


def test_match_stack_lifo_sort_and_delete_middle() -> None:
    stack = MatchStack()
    assert stack.is_empty()
    for ts in [100, 400, 200, 500, 300]:
        stack.push({"timestamp": ts})

    assert stack.size() == 5
    assert stack.peek()["timestamp"] == 300

    stack.sort_stack(key_fn=lambda item: item["timestamp"])
    assert [m["timestamp"] for m in stack.to_list()] == [500, 400, 300, 200, 100]

    removed = stack.delete_middle()
    assert removed["timestamp"] == 300
    assert stack.size() == 4
    assert stack.pop()["timestamp"] == 500


def test_sync_queue_fifo_and_reverse_recursive() -> None:
    queue = SyncQueue()
    assert queue.is_empty()
    queue.enqueue(SyncJob("chess", "viditchess"))
    queue.enqueue(SyncJob("lichess", "DrNykterstein"))
    queue.enqueue(SyncJob("dota", "105248644"))
    assert queue.size() == 3

    queue.reverse_recursive()
    assert [job.game_key for job in queue.to_list()] == ["dota", "lichess", "chess"]

    queue.reverse_recursive()
    executed = queue.execute_all(lambda job: job.game_key)
    assert executed == ["chess", "lichess", "dota"]
    assert queue.is_empty()


def test_custom_hashmap_collisions_rehash_and_inplace_update() -> None:
    hm = CustomHashMap(initial_capacity=7)
    # Insert 5 items -> load factor 5/7 = 0.714 <= 0.75 (no rehash yet)
    for i in range(5):
        hm.put(f"k_{i}", i)
    initial_cap = hm._capacity
    assert initial_cap == 7

    # Updating an existing key at 5/7 must NOT trigger rehash
    hm.put("k_2", 222)
    assert hm._capacity == 7
    assert hm.get("k_2") == 222
    assert hm.size() == 5

    # Force collisions & dynamic rehashing past 0.75
    for i in range(5, 25):
        hm.put(f"k_{i}", i * 10)
    assert hm.size() == 25
    assert hm._capacity > 7
    assert hm.load_factor() <= 0.75
    assert hm.get("k_19") == 190
    assert hm.remove("k_19") is True
    assert hm.contains("k_19") is False


def test_badge_bst_and_custom_hashset() -> None:
    bst = BadgeBST(preload_defaults=True)
    assert bst.is_valid_bst() is True
    assert [t[0] for t in bst.inorder_traversal()] == [0, 400, 900, 1600, 2600, 4000]

    tier = bst.find_rank_and_next(1050)
    assert tier["current_tier"] == "Gold Tactician"
    assert tier["next_tier"] == "Diamond Vanguard"
    assert tier["points_to_next"] == 550

    legend = bst.find_rank_and_next(4300)
    assert legend["current_tier"] == "Nexus Legend"
    assert legend["next_tier"] is None
    assert legend["points_to_next"] == 0

    badge_set = CustomHashSet(initial_capacity=7)
    assert badge_set.add("Centurion: 100+ Wins") is True
    assert badge_set.add("Centurion: 100+ Wins") is False
    for i in range(12):
        badge_set.add(f"Badge_{i}")
    assert badge_set.size() == 13
    assert badge_set.contains("Centurion: 100+ Wins") is True


def test_max_heap_ranking_topk_kth_and_missing_alias() -> None:
    heap = MaxHeap()
    assert heap.get_rank_and_percentile("Nobody#00") == (None, 0.0, 0)

    for idx, score in enumerate([450.0, 1900.0, 880.0, 4100.0, 2750.0]):
        heap.insert(LeaderboardEntry(f"Gamer#{idx}", score, "Tier", ["Chess.com"], 54.0))

    assert [e.mastery_score for e in heap.get_top_k(3)] == [4100.0, 2750.0, 1900.0]
    kth = heap.get_kth_largest(2)
    assert kth is not None and kth.mastery_score == 2750.0

    rank, pct, total = heap.get_rank_and_percentile("Gamer#3")
    assert rank == 1 and pct == 100.0 and total == 5

    missing_rank, missing_pct, missing_total = heap.get_rank_and_percentile("Unknown#999")
    assert missing_rank is None
    assert missing_pct == 0.0
    assert missing_total == 5


def test_skill_graph_distinct_scores_on_single_game() -> None:
    graph = SkillGraph()

    # Single-mode Chess Bullet: Decision Speed (1.00) > Adaptability (0.85) >
    # Tactical Precision (0.65) > Focus & Endurance (0.50) > Strategic Foresight (0.40)
    bullet_only = CustomHashMap()
    bullet_only.put(
        "Chess_Bullet",
        ModeStats(
            game="Chess.com",
            mode_name="Bullet",
            mode_key="Chess_Bullet",
            wins=300,
            losses=200,
            total_matches=500,
            playtime_minutes=1000.0,
            win_rate=60.0,
            rating=2100,
        ),
    )
    bullet_scores = graph.bfs_propagate(bullet_only)
    assert bullet_scores.get("Decision Speed") > bullet_scores.get("Adaptability")
    assert bullet_scores.get("Adaptability") > bullet_scores.get("Tactical Precision")
    assert bullet_scores.get("Tactical Precision") > bullet_scores.get("Focus & Endurance")
    assert bullet_scores.get("Focus & Endurance") > bullet_scores.get("Strategic Foresight")

    # Single-mode Dota 2: Adaptability / Focus & Endurance (0.95) > Decision Speed (0.80) >
    # Strategic Foresight (0.75) > Tactical Precision (0.70)
    dota_only = CustomHashMap()
    dota_only.put(
        "Dota2_MOBA",
        ModeStats(
            game="Dota 2",
            mode_name="MOBA",
            mode_key="Dota2_MOBA",
            wins=1500,
            losses=1100,
            total_matches=2600,
            playtime_minutes=90000.0,
            win_rate=57.7,
        ),
    )
    dota_scores = graph.bfs_propagate(dota_only)
    assert dota_scores.get("Adaptability") > dota_scores.get("Decision Speed")
    assert dota_scores.get("Decision Speed") > dota_scores.get("Tactical Precision")
    distinct_vals = set(int(v) for v in dota_scores.values())
    assert len(distinct_vals) >= 4
    assert len(graph.generate_insights(dota_scores, dota_only)) == 3
