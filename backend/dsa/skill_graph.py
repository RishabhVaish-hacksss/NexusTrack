"""
Unit VI - Weighted Adjacency List Graph & Traversals (BFS / DFS) for Skill Analytics.

Connects Game/Mode nodes (`Chess_Rapid`, `Chess_Blitz`, `Chess_Bullet`,
`Lichess_Tactics`, `Lichess_Rapid`, `Lichess_Blitz`, `Lichess_Bullet`,
`Dota2_MOBA`) to 5 Core Gamer Skills:
    1. Strategic Foresight
    2. Decision Speed
    3. Tactical Precision
    4. Focus & Endurance
    5. Adaptability

Uses our custom `CustomHashMap`, `SyncQueue`, `CustomHashSet`, and linked-list
`EdgeNode` adjacency lists (ZERO built-in `dict` or `set` inside graph logic).

Complexity Summary (V = vertices, E = edges):
    add_edge(u, v, weight):
        Time:  Omega(1), Theta(1) amortized, O(V) worst-case hash collision
        Space: Omega(1), Theta(1), O(1)
    bfs_propagate(mode_stats_map):
        Time:  Omega(V + E), Theta(V + E), O(V + E)
        Space: Omega(V), Theta(V), O(V)
    dfs_traverse(start_node):
        Time:  Omega(V + E), Theta(V + E), O(V + E)
        Space: Omega(V), Theta(V), O(V)
"""

import math
from typing import Any, Optional

from .bst_and_set import CustomHashSet
from .custom_hashmap import CustomHashMap, ModeStats
from .queue_sync import SyncQueue


CORE_SKILLS = (
    "Strategic Foresight",
    "Decision Speed",
    "Tactical Precision",
    "Focus & Endurance",
    "Adaptability",
)


class EdgeNode:
    """Linked-list node representing a weighted directed edge in the adjacency list."""

    __slots__ = ("target", "weight", "next")

    def __init__(self, target: str, weight: float, next_node: Optional["EdgeNode"] = None) -> None:
        self.target = target
        self.weight = weight
        self.next = next_node


class SkillGraph:
    """
    Weighted Directed Adjacency List Graph propagating cross-game ModeStats
    into normalized 0-100 Core Gamer Skill scores via BFS and DFS traversals.
    """

    def __init__(self) -> None:
        self._adj: CustomHashMap = CustomHashMap(initial_capacity=29)
        self._skill_nodes: CustomHashSet = CustomHashSet(initial_capacity=11)
        for skill in CORE_SKILLS:
            self._skill_nodes.add(skill)
            if not self._adj.contains(skill):
                self._adj.put(skill, None)
        self._build_default_topology()

    def add_edge(self, source: str, target: str, weight: float) -> None:
        """Add a weighted edge `source -> target` to the custom adjacency list."""
        if not self._adj.contains(source):
            self._adj.put(source, None)
        if not self._adj.contains(target):
            self._adj.put(target, None)
        head = self._adj.get(source, None)
        self._adj.put(source, EdgeNode(target, weight, head))

    def _build_default_topology(self) -> None:
        """
        Connect Game/Mode vertices to the 5 Core Gamer Skill vertices.
        Weights reflect domain skill transfer across games.
        """
        topology = [
            # Chess.com Rapid: high foresight & endurance
            ("Chess_Rapid", "Strategic Foresight", 0.95),
            ("Chess_Rapid", "Tactical Precision", 0.80),
            ("Chess_Rapid", "Focus & Endurance", 0.85),
            ("Chess_Rapid", "Decision Speed", 0.45),
            ("Chess_Rapid", "Adaptability", 0.65),
            # Chess.com Blitz: balanced speed + tactics
            ("Chess_Blitz", "Decision Speed", 0.85),
            ("Chess_Blitz", "Tactical Precision", 0.80),
            ("Chess_Blitz", "Strategic Foresight", 0.65),
            ("Chess_Blitz", "Adaptability", 0.75),
            ("Chess_Blitz", "Focus & Endurance", 0.55),
            # Chess.com Bullet: peak decision speed & reflex adaptability
            ("Chess_Bullet", "Decision Speed", 1.00),
            ("Chess_Bullet", "Adaptability", 0.85),
            ("Chess_Bullet", "Tactical Precision", 0.65),
            ("Chess_Bullet", "Focus & Endurance", 0.50),
            ("Chess_Bullet", "Strategic Foresight", 0.40),
            # Lichess Tactics / Puzzles: pure calculation precision
            ("Lichess_Tactics", "Tactical Precision", 1.00),
            ("Lichess_Tactics", "Strategic Foresight", 0.80),
            ("Lichess_Tactics", "Focus & Endurance", 0.65),
            ("Lichess_Tactics", "Decision Speed", 0.50),
            ("Lichess_Tactics", "Adaptability", 0.55),
            # Lichess Rapid / Blitz / Bullet
            ("Lichess_Rapid", "Strategic Foresight", 0.95),
            ("Lichess_Rapid", "Tactical Precision", 0.80),
            ("Lichess_Rapid", "Focus & Endurance", 0.85),
            ("Lichess_Rapid", "Decision Speed", 0.45),
            ("Lichess_Rapid", "Adaptability", 0.65),
            ("Lichess_Blitz", "Decision Speed", 0.85),
            ("Lichess_Blitz", "Tactical Precision", 0.80),
            ("Lichess_Blitz", "Strategic Foresight", 0.65),
            ("Lichess_Blitz", "Adaptability", 0.75),
            ("Lichess_Blitz", "Focus & Endurance", 0.55),
            ("Lichess_Bullet", "Decision Speed", 1.00),
            ("Lichess_Bullet", "Adaptability", 0.85),
            ("Lichess_Bullet", "Tactical Precision", 0.65),
            ("Lichess_Bullet", "Focus & Endurance", 0.50),
            ("Lichess_Bullet", "Strategic Foresight", 0.40),
            # Dota 2 MOBA: extreme adaptability, endurance, & macro foresight
            ("Dota2_MOBA", "Adaptability", 0.95),
            ("Dota2_MOBA", "Focus & Endurance", 0.95),
            ("Dota2_MOBA", "Decision Speed", 0.80),
            ("Dota2_MOBA", "Strategic Foresight", 0.75),
            ("Dota2_MOBA", "Tactical Precision", 0.70),
        ]
        for src, dst, w in topology:
            self.add_edge(src, dst, w)

    def _compute_mode_signal(self, stats: ModeStats) -> float:
        """
        Compute a 0..100 raw strength score for a single Game/Mode node
        from wins, win-rate, rating, and playtime.
        """
        if stats.total_matches <= 0 and stats.rating <= 0:
            return 0.0

        win_factor = min(35.0, math.log1p(max(0, stats.wins)) * 5.2)
        wr_factor = min(30.0, max(0.0, stats.win_rate) * 0.48)
        time_factor = min(15.0, math.log1p(max(0.0, stats.playtime_minutes)) * 2.1)

        if stats.mode_key == "Dota2_MOBA":
            # Dota 2 uses KDA/win volume & experience signal
            rating_factor = min(20.0, math.log1p(max(0, stats.total_matches)) * 2.5)
        else:
            # Chess/Lichess rating scaled cleanly from 600..2800
            normalized_elo = max(0.0, (stats.rating - 600) / 2200.0)
            rating_factor = min(25.0, normalized_elo * 25.0)

        return min(100.0, win_factor + wr_factor + time_factor + rating_factor)

    def bfs_propagate(self, mode_stats_map: CustomHashMap) -> CustomHashMap:
        """
        Perform Breadth-First Search (using `SyncQueue`) from every active
        Game/Mode node to propagate weighted mastery points into Core Skill nodes.
        Returns a `CustomHashMap` mapping skill_name -> normalized 0..100 score.
        """
        raw_totals = CustomHashMap(initial_capacity=11)
        mode_counts = CustomHashMap(initial_capacity=11)
        for skill in CORE_SKILLS:
            raw_totals.put(skill, 0.0)
            mode_counts.put(skill, 0)

        queue = SyncQueue()
        active_modes = mode_stats_map.items()
        for mode_key, stats in active_modes:
            signal = self._compute_mode_signal(stats)
            if signal > 0.0 and self._adj.contains(mode_key):
                queue.enqueue((mode_key, signal))

        while not queue.is_empty():
            node_name, incoming_signal = queue.dequeue()
            edge = self._adj.get(node_name, None)
            while edge is not None:
                if self._skill_nodes.contains(edge.target):
                    prev_total = raw_totals.get(edge.target, 0.0)
                    prev_cnt = mode_counts.get(edge.target, 0)
                    raw_totals.put(edge.target, prev_total + incoming_signal * edge.weight)
                    mode_counts.put(edge.target, prev_cnt + 1)
                edge = edge.next

        # Multi-game synergy bonus via DFS reachability count
        reachable_skills = self.dfs_reachable_skills(mode_stats_map)
        synergy_bonus = min(10.0, reachable_skills.size() * 1.5)
        active_game_count = self._count_unique_games(mode_stats_map)
        diversity_boost = min(8.0, max(0, active_game_count - 1) * 4.0)

        normalized_scores = CustomHashMap(initial_capacity=11)
        for skill in CORE_SKILLS:
            cnt = mode_counts.get(skill, 0)
            if cnt > 0:
                weighted_score = raw_totals.get(skill, 0.0) / cnt
                score = min(99, max(18, int(round(weighted_score + synergy_bonus * 0.4 + diversity_boost))))
            else:
                score = 0
            normalized_scores.put(skill, score)

        return normalized_scores

    def dfs_reachable_skills(self, mode_stats_map: CustomHashMap) -> CustomHashSet:
        """
        Run Depth-First Search across the graph from all active modes to collect
        reachable Core Skill vertices without duplicates (uses `CustomHashSet`).
        """
        visited = CustomHashSet(initial_capacity=23)
        reachable_skills = CustomHashSet(initial_capacity=11)

        for mode_key, stats in mode_stats_map.items():
            if self._compute_mode_signal(stats) > 0.0 and self._adj.contains(mode_key):
                self._dfs_visit(mode_key, visited, reachable_skills)

        return reachable_skills

    def _dfs_visit(
        self,
        node: str,
        visited: CustomHashSet,
        reachable_skills: CustomHashSet,
    ) -> None:
        if visited.contains(node):
            return
        visited.add(node)
        if self._skill_nodes.contains(node):
            reachable_skills.add(node)

        edge = self._adj.get(node, None)
        while edge is not None:
            if not visited.contains(edge.target):
                self._dfs_visit(edge.target, visited, reachable_skills)
            edge = edge.next

    def _count_unique_games(self, mode_stats_map: CustomHashMap) -> int:
        games = CustomHashSet(initial_capacity=7)
        for _, stats in mode_stats_map.items():
            if stats.total_matches > 0 or stats.rating > 0:
                games.add(stats.game)
        return games.size()

    def generate_insights(
        self,
        skill_scores: CustomHashMap,
        mode_stats_map: CustomHashMap,
    ) -> list[str]:
        """
        Produce 3 personalized, data-backed insights explaining why the player
        achieved their strongest and growth-opportunity skill scores.
        """
        # Find top 2 skills and lowest skill via linear pass (no built-in sort)
        top_skill = CORE_SKILLS[0]
        top_score = -1
        second_skill = CORE_SKILLS[1]
        second_score = -1
        weakest_skill = CORE_SKILLS[0]
        weakest_score = 101

        for skill in CORE_SKILLS:
            sc = int(skill_scores.get(skill, 0))
            if sc > top_score:
                second_skill, second_score = top_skill, top_score
                top_skill, top_score = skill, sc
            elif sc > second_score:
                second_skill, second_score = skill, sc
            if sc < weakest_score:
                weakest_skill, weakest_score = skill, sc

        # Identify highest-volume and highest-win-rate modes via linear scan
        best_wr_mode: Optional[ModeStats] = None
        most_played_mode: Optional[ModeStats] = None
        for _, stats in mode_stats_map.items():
            if stats.total_matches <= 0:
                continue
            if best_wr_mode is None or stats.win_rate > best_wr_mode.win_rate:
                best_wr_mode = stats
            if most_played_mode is None or stats.total_matches > most_played_mode.total_matches:
                most_played_mode = stats

        insights: list[str] = []

        if most_played_mode is not None:
            insights.append(
                f"Your {top_skill} ({top_score}/100) leads your profile, anchored by "
                f"{most_played_mode.total_matches:,} matches in {most_played_mode.game} "
                f"{most_played_mode.mode_name}"
                + (
                    f" at a {most_played_mode.rating} rating."
                    if most_played_mode.rating > 0
                    else f" with {most_played_mode.wins:,} career wins."
                )
            )
        else:
            insights.append(
                f"Your {top_skill} ({top_score}/100) stands out as your primary competitive pillar."
            )

        if best_wr_mode is not None:
            insights.append(
                f"{second_skill} ({second_score}/100) is reinforced by a sharp "
                f"{best_wr_mode.win_rate:.1f}% win rate in {best_wr_mode.game} {best_wr_mode.mode_name}."
            )
        else:
            insights.append(
                f"{second_skill} ({second_score}/100) closely backs up your core playstyle."
            )

        if self._count_unique_games(mode_stats_map) > 1:
            insights.append(
                f"Cross-title synergy boosts your profile: balancing multiple games lifts "
                f"your {weakest_skill} ({weakest_score}/100) — pushing more volume there will round out your pentagon."
            )
        else:
            insights.append(
                f"Growth opportunity in {weakest_skill} ({weakest_score}/100): linking an additional "
                f"game or high-tempo mode will unlock higher multi-discipline synergy."
            )

        return insights

    def to_payload(self, skill_scores: CustomHashMap) -> list[dict[str, Any]]:
        """Serialize ordered 5-axis skill scores for the Radar Chart."""
        return [
            {"skill": skill, "score": int(skill_scores.get(skill, 0))}
            for skill in CORE_SKILLS
        ]
