"""
NexusTrack FastAPI Backend Server.

Exposes:
    GET  /health          -> Server status & ranked player count
    POST /api/sync        -> Runs live FIFO SyncQueue + all 6 DSA modules
    GET  /api/leaderboard -> Returns global anonymous Max-Heap rankings
"""

import json
import math
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from dsa import (
    BadgeBST,
    CustomHashMap,
    CustomHashSet,
    LeaderboardEntry,
    MaxHeap,
    SkillGraph,
)
from game_fetcher import GameFetchError, run_sync_pipeline


BASE_DIR = Path(__file__).resolve().parent
LEADERBOARD_DB_PATH = BASE_DIR / "leaderboard_db.json"

app = FastAPI(
    title="NexusTrack API",
    description="Cross-Game Mastery, Skill Analytics & Global Anonymous Leaderboard",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SyncRequest(BaseModel):
    alias: str = Field(default="NightStalker#07", min_length=2, max_length=32)
    chess_username: Optional[str] = Field(default="")
    lichess_username: Optional[str] = Field(default="")
    dota_account_id: Optional[str] = Field(default="")


def _load_leaderboard_records() -> list[dict[str, Any]]:
    if not LEADERBOARD_DB_PATH.exists():
        return []
    with LEADERBOARD_DB_PATH.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    return data if isinstance(data, list) else []


def _save_leaderboard_records(records: list[dict[str, Any]]) -> None:
    with LEADERBOARD_DB_PATH.open("w", encoding="utf-8") as fh:
        json.dump(records, fh, indent=2)


def _build_max_heap(records: list[dict[str, Any]]) -> MaxHeap:
    heap = MaxHeap()
    for rec in records:
        heap.insert(
            LeaderboardEntry(
                alias=str(rec.get("alias", "Player#000")),
                mastery_score=float(rec.get("mastery_score", 0.0)),
                rank_tier=str(rec.get("rank_tier", "Bronze Rookie")),
                games_connected=list(rec.get("games_connected", [])),
                win_rate=float(rec.get("win_rate", 0.0)),
            )
        )
    return heap


def _upsert_leaderboard_player(
    alias: str,
    mastery_score: float,
    rank_tier: str,
    games_connected: list[str],
    win_rate: float,
) -> tuple[MaxHeap, int, float, int]:
    """Persist player into `leaderboard_db.json` and rank via `MaxHeap`."""
    records = _load_leaderboard_records()
    clean_alias = alias.strip() or "NightStalker#07"
    updated = False
    for rec in records:
        if str(rec.get("alias", "")).lower() == clean_alias.lower():
            rec["alias"] = clean_alias
            rec["mastery_score"] = round(mastery_score, 1)
            rec["rank_tier"] = rank_tier
            rec["games_connected"] = games_connected
            rec["win_rate"] = round(win_rate, 1)
            updated = True
            break

    if not updated:
        records.append(
            {
                "alias": clean_alias,
                "mastery_score": round(mastery_score, 1),
                "rank_tier": rank_tier,
                "games_connected": games_connected,
                "win_rate": round(win_rate, 1),
            }
        )

    _save_leaderboard_records(records)
    heap = _build_max_heap(records)
    rank, percentile, total_players = heap.get_rank_and_percentile(clean_alias)
    resolved_rank = rank if rank is not None else total_players
    return heap, resolved_rank, percentile, total_players


def _compute_mastery_score(
    mode_map: CustomHashMap,
    skill_scores_map: CustomHashMap,
    unique_games_count: int,
) -> float:
    """
    Compute cross-game Mastery Score aligned with BadgeBST tiers (0..4500+).
    Uses top mode contributions + cross-game synergy + SkillGraph average.
    """
    mode_values = mode_map.values()
    if not mode_values:
        return 0.0

    # Gather per-mode scores without built-in sort; compute weighted average + breadth
    total_mode_points = 0.0
    highest_mode_points = 0.0
    for stats in mode_values:
        vol_pts = min(220.0, math.log1p(max(0, stats.wins)) * 34.0)
        wr_pts = min(180.0, max(0.0, stats.win_rate) * 2.8)
        if stats.mode_key == "Dota2_MOBA":
            tier_pts = min(320.0, math.log1p(max(0, stats.total_matches)) * 38.0)
        else:
            tier_pts = min(340.0, max(0.0, (stats.rating - 500) / 2300.0) * 340.0)
        pts = vol_pts + wr_pts + tier_pts
        total_mode_points += pts
        if pts > highest_mode_points:
            highest_mode_points = pts

    # Combine peak mode mastery, breadth across modes, and skill pentagon mean
    avg_mode_points = total_mode_points / len(mode_values)
    breadth_bonus = min(1450.0, len(mode_values) * 185.0)
    synergy_bonus = max(0, unique_games_count - 1) * 320.0

    skill_vals = [int(v) for v in skill_scores_map.values()]
    avg_skill = (sum(skill_vals) / len(skill_vals)) if skill_vals else 0.0
    skill_bonus = avg_skill * 11.5

    raw_score = highest_mode_points * 1.15 + avg_mode_points * 0.85 + breadth_bonus + synergy_bonus + skill_bonus
    return round(min(4950.0, max(50.0, raw_score)), 1)


def _unlock_achievements(
    mode_map: CustomHashMap,
    total_wins: int,
    total_matches: int,
    overall_wr: float,
    total_playtime_min: float,
    unique_games_count: int,
) -> list[str]:
    """Evaluate unlocked achievement badges and deduplicate via `CustomHashSet`."""
    badges = CustomHashSet(initial_capacity=17)

    if total_wins >= 100:
        badges.add("Centurion: 100+ Wins")
    if total_wins >= 1000:
        badges.add("Millennium Tactician: 1K+ Wins")
    if unique_games_count >= 2:
        badges.add("Multi-Genre Gamer")
    if overall_wr >= 55.0 and total_matches >= 20:
        badges.add("High Precision >55% WR")
    if total_playtime_min >= 3000:
        badges.add("Marathoner")

    speed_matches = 0
    for key, stats in mode_map.items():
        if "Blitz" in key or "Bullet" in key:
            speed_matches += stats.total_matches
        if key == "Lichess_Tactics" and stats.total_matches >= 100:
            badges.add("Tactical Specialist")
        if key == "Dota2_MOBA" and stats.total_matches >= 100:
            badges.add("MOBA Veteran")

    if speed_matches >= 200:
        badges.add("Speed Demon")
    if badges.size() == 0 and total_matches > 0:
        badges.add("First Blood: Synced")

    return badges.to_list()


@app.get("/")
def root_status() -> dict[str, str]:
    return {
        "service": "NexusTrack Engine",
        "status": "online",
        "docs": "/docs",
    }


@app.get("/health")
def health_check() -> dict[str, Any]:
    records = _load_leaderboard_records()
    return {
        "status": "ok",
        "service": "NexusTrack",
        "players_ranked": len(records),
    }


@app.post("/api/sync")
def sync_player_mastery(payload: SyncRequest) -> dict[str, Any]:
    try:
        pipeline = run_sync_pipeline(
            chess_username=payload.chess_username,
            lichess_username=payload.lichess_username,
            dota_account_id=payload.dota_account_id,
        )
    except GameFetchError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    mode_map: CustomHashMap = pipeline["mode_map"]
    match_stack = pipeline["match_stack"]
    synced_games: list[dict[str, Any]] = pipeline["synced_games"]
    games_connected = [g["game"] for g in synced_games]

    # Aggregate totals from CustomHashMap
    total_wins = 0
    total_losses = 0
    total_draws = 0
    total_matches = 0
    total_playtime_min = 0.0
    raw_modes: list[dict[str, Any]] = []

    for _, stats in mode_map.items():
        total_wins += stats.wins
        total_losses += stats.losses
        total_draws += stats.draws
        total_matches += stats.total_matches
        total_playtime_min += stats.playtime_minutes
        raw_modes.append(stats.to_payload())

    # Group modes neatly by game order without built-in .sort()
    modes_payload: list[dict[str, Any]] = []
    preferred_order = ("Chess.com", "Lichess", "Dota 2")
    for game_name in preferred_order:
        for mode_item in raw_modes:
            if mode_item["game"] == game_name:
                modes_payload.append(mode_item)
    for mode_item in raw_modes:
        if mode_item["game"] not in preferred_order:
            modes_payload.append(mode_item)

    decided = total_wins + total_losses + total_draws
    overall_wr = round((total_wins / decided) * 100.0, 1) if decided > 0 else 0.0

    # Unit VI: SkillGraph (BFS propagation + DFS reachability + 3 insights)
    skill_graph = SkillGraph()
    skill_scores_map = skill_graph.bfs_propagate(mode_map)
    skill_axes = skill_graph.to_payload(skill_scores_map)
    insights = skill_graph.generate_insights(skill_scores_map, mode_map)

    # Identify top skill via linear pass
    top_skill = skill_axes[0] if skill_axes else {"skill": "Strategic Foresight", "score": 0}
    for ax in skill_axes:
        if ax["score"] > top_skill["score"]:
            top_skill = ax

    # Compute overall Mastery Score
    mastery_score = _compute_mastery_score(mode_map, skill_scores_map, len(games_connected))

    # Unit IV: BadgeBST + CustomHashSet
    badge_bst = BadgeBST(preload_defaults=True)
    if not badge_bst.is_valid_bst():
        raise HTTPException(status_code=500, detail="Internal rank tree validation failed.")
    rank_info = badge_bst.find_rank_and_next(mastery_score)
    achievements = _unlock_achievements(
        mode_map=mode_map,
        total_wins=total_wins,
        total_matches=total_matches,
        overall_wr=overall_wr,
        total_playtime_min=total_playtime_min,
        unique_games_count=len(games_connected),
    )

    # Unit V: MaxHeap Global Leaderboard upsert & ranking
    heap, global_rank, percentile, total_players = _upsert_leaderboard_player(
        alias=payload.alias,
        mastery_score=mastery_score,
        rank_tier=rank_info["current_tier"],
        games_connected=games_connected,
        win_rate=overall_wr,
    )
    top_leaderboard = [
        entry.to_payload(rank=idx + 1)
        for idx, entry in enumerate(heap.get_top_k(25))
    ]

    # Unit I: MatchStack recent matches (most recent on top)
    recent_matches = match_stack.to_list()[:15]

    return {
        "alias": payload.alias.strip() or "NightStalker#07",
        "mastery_score": mastery_score,
        "rank_info": rank_info,
        "global_rank": global_rank,
        "percentile": percentile,
        "total_players": total_players,
        "top_skill": top_skill,
        "summary": {
            "total_wins": total_wins,
            "total_losses": total_losses,
            "total_draws": total_draws,
            "total_matches": total_matches,
            "overall_win_rate": overall_wr,
            "total_playtime_hours": round(total_playtime_min / 60.0, 1),
            "games_connected": games_connected,
        },
        "synced_games": synced_games,
        "warnings": pipeline["warnings"],
        "timeframes": pipeline["timeframes"],
        "modes": modes_payload,
        "skills": skill_axes,
        "insights": insights,
        "achievements": achievements,
        "recent_matches": recent_matches,
        "leaderboard": top_leaderboard,
    }


@app.get("/api/leaderboard")
def get_global_leaderboard(
    limit: int = Query(default=25, ge=1, le=100),
    alias: Optional[str] = Query(default=None),
) -> dict[str, Any]:
    records = _load_leaderboard_records()
    heap = _build_max_heap(records)
    top_entries = heap.get_top_k(limit)
    leaderboard = [
        entry.to_payload(rank=idx + 1)
        for idx, entry in enumerate(top_entries)
    ]

    user_standing: Optional[dict[str, Any]] = None
    if alias and alias.strip():
        rank, percentile, total = heap.get_rank_and_percentile(alias.strip())
        if rank is not None:
            user_standing = {
                "alias": alias.strip(),
                "rank": rank,
                "percentile": percentile,
                "total_players": total,
            }

    return {
        "total_players": heap.size(),
        "leaderboard": leaderboard,
        "user_standing": user_standing,
    }
