"""
Live Keyless Public API Clients & Timeframe Analytics Aggregator for NexusTrack.

Fetches real live data from:
    1. Chess.com Public API (stats + latest monthly games archive)
    2. Lichess.org Public API (user profile + recent 10 NDJSON games)
    3. OpenDota Public API (player profile + W/L + recentMatches)

Queues and executes only the games where a non-empty username/ID is provided
using `SyncQueue`, stores per-mode stats in `CustomHashMap`, and pushes
cross-game recent matches onto `MatchStack`.
"""

import json
import math
import time
from datetime import datetime, timezone
from typing import Any, Optional

import requests

from dsa import CustomHashMap, MatchStack, ModeStats, SyncJob, SyncQueue


USER_AGENT_HEADERS = {
    "User-Agent": "NexusTrack/1.0 (Student Project; contact@nexustrack.local)"
}
REQUEST_TIMEOUT = 8

SECONDS_DAY = 86400
SECONDS_WEEK = 7 * SECONDS_DAY
SECONDS_MONTH = 30 * SECONDS_DAY


class GameFetchError(Exception):
    """Raised when a requested game profile cannot be fetched or does not exist."""


def _calc_win_rate(wins: int, total: int) -> float:
    if total <= 0:
        return 0.0
    return round((wins / total) * 100.0, 1)


def _calc_mode_mastery(wins: int, total: int, win_rate: float, rating: int, is_moba: bool = False) -> float:
    """Compute a normalized 0..100 mastery percentage for a specific game mode."""
    if total <= 0 and rating <= 0:
        return 0.0
    volume_score = min(30.0, math.log1p(max(0, total)) * 4.2)
    wr_score = min(35.0, max(0.0, win_rate) * 0.56)
    if is_moba:
        skill_score = min(35.0, math.log1p(max(0, wins)) * 4.6)
    else:
        elo_norm = max(0.0, (rating - 500) / 2300.0)
        skill_score = min(35.0, elo_norm * 35.0)
    return min(99.5, round(volume_score + wr_score + skill_score, 1))


def _format_iso_utc(ts: int) -> str:
    if ts <= 0:
        return ""
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def _parse_chesscom_result(user_result: str) -> str:
    if user_result == "win":
        return "WIN"
    draw_codes = {
        "agreed",
        "stalemate",
        "repetition",
        "insufficient",
        "timevsinsufficient",
        "50move",
    }
    if user_result in draw_codes:
        return "DRAW"
    return "LOSS"


def _estimate_chess_duration_minutes(time_class: str, time_control: str) -> float:
    """Estimate realistic match duration in minutes from Chess.com time control."""
    if time_control and "+" in time_control:
        parts = time_control.split("+")
        try:
            base_sec = int(parts[0])
            inc_sec = int(parts[1])
            return round(max(1.0, (base_sec * 1.4 + inc_sec * 35) / 60.0), 1)
        except ValueError:
            pass
    elif time_control and time_control.isdigit():
        return round(max(1.0, (int(time_control) * 1.35) / 60.0), 1)

    defaults = {"bullet": 2.0, "blitz": 5.5, "rapid": 13.0, "daily": 20.0}
    return defaults.get(time_class.lower(), 6.0)


def fetch_chesscom(
    username: str,
    mode_map: CustomHashMap,
    match_stack: MatchStack,
    raw_matches_for_timeframes: list[dict[str, Any]],
) -> dict[str, Any]:
    """Fetch Chess.com player stats and latest monthly archive games."""
    clean_user = username.strip()
    stats_url = f"https://api.chess.com/pub/player/{clean_user}/stats"
    archives_url = f"https://api.chess.com/pub/player/{clean_user}/games/archives"

    try:
        resp = requests.get(stats_url, headers=USER_AGENT_HEADERS, timeout=REQUEST_TIMEOUT)
    except requests.RequestException as exc:
        raise GameFetchError(f"Chess.com network error for '{clean_user}': {exc}") from exc

    if resp.status_code == 404:
        raise GameFetchError(f"Chess.com player '{clean_user}' not found (404).")
    if resp.status_code != 200:
        raise GameFetchError(f"Chess.com API returned HTTP {resp.status_code}.")

    stats_data = resp.json()
    mode_specs = [
        ("chess_rapid", "Rapid", "Chess_Rapid", 12.0),
        ("chess_blitz", "Blitz", "Chess_Blitz", 5.0),
        ("chess_bullet", "Bullet", "Chess_Bullet", 2.0),
    ]

    modes_added = 0
    for api_key, label, mode_key, avg_min in mode_specs:
        block = stats_data.get(api_key)
        if not block:
            continue
        record = block.get("record", {})
        wins = int(record.get("win", 0))
        losses = int(record.get("loss", 0))
        draws = int(record.get("draw", 0))
        total = wins + losses + draws
        rating = int(block.get("last", {}).get("rating", 0))
        if total == 0 and rating == 0:
            continue

        wr = _calc_win_rate(wins, total)
        playtime_min = round(total * avg_min, 1)
        mastery_pct = _calc_mode_mastery(wins, total, wr, rating, is_moba=False)
        mode_map.put(
            mode_key,
            ModeStats(
                game="Chess.com",
                mode_name=label,
                mode_key=mode_key,
                wins=wins,
                losses=losses,
                draws=draws,
                total_matches=total,
                playtime_minutes=playtime_min,
                win_rate=wr,
                rating=rating,
                mastery_pct=mastery_pct,
            ),
        )
        modes_added += 1

    # Fetch recent archive for real timestamps & recent matches
    try:
        arch_resp = requests.get(archives_url, headers=USER_AGENT_HEADERS, timeout=REQUEST_TIMEOUT)
        if arch_resp.status_code == 200:
            archives = arch_resp.json().get("archives", [])
            if archives:
                # Inspect up to last 2 monthly archives so 30-day windows stay accurate
                recent_archives = archives[-2:] if len(archives) >= 2 else archives[-1:]
                collected_games: list[dict[str, Any]] = []
                for arch_url in recent_archives:
                    g_resp = requests.get(arch_url, headers=USER_AGENT_HEADERS, timeout=REQUEST_TIMEOUT)
                    if g_resp.status_code == 200:
                        collected_games.extend(g_resp.json().get("games", []))

                target_lower = clean_user.lower()
                # Process newest slice (last 80 games from recent archives)
                for g in collected_games[-80:]:
                    end_ts = int(g.get("end_time", 0))
                    if end_ts <= 0:
                        continue
                    white = g.get("white", {})
                    black = g.get("black", {})
                    is_white = str(white.get("username", "")).lower() == target_lower
                    me = white if is_white else black
                    opp = black if is_white else white
                    outcome = _parse_chesscom_result(str(me.get("result", "")))
                    t_class = str(g.get("time_class", "blitz")).capitalize()
                    dur_min = _estimate_chess_duration_minutes(
                        t_class, str(g.get("time_control", ""))
                    )
                    match_obj = {
                        "game": "Chess.com",
                        "mode": t_class,
                        "result": outcome,
                        "rating": int(me.get("rating", 0)),
                        "opponent": str(opp.get("username", "Opponent")),
                        "detail": f"vs {opp.get('username', 'Opponent')} ({opp.get('rating', '?')})",
                        "duration_minutes": dur_min,
                        "timestamp": end_ts,
                        "played_at": _format_iso_utc(end_ts),
                        "url": g.get("url", ""),
                    }
                    raw_matches_for_timeframes.append(match_obj)

                for m in raw_matches_for_timeframes[-12:]:
                    if m["game"] == "Chess.com":
                        match_stack.push(m)
    except requests.RequestException:
        # Stats succeeded even if archive endpoint timed out
        pass

    return {
        "game": "Chess.com",
        "username": clean_user,
        "modes_synced": modes_added,
    }


def fetch_lichess(
    username: str,
    mode_map: CustomHashMap,
    match_stack: MatchStack,
    raw_matches_for_timeframes: list[dict[str, Any]],
) -> dict[str, Any]:
    """Fetch Lichess.org user stats and recent 10 games in NDJSON format."""
    clean_user = username.strip()
    user_url = f"https://lichess.org/api/user/{clean_user}"
    games_url = f"https://lichess.org/api/games/user/{clean_user}?max=10&pgnInJson=false"

    try:
        resp = requests.get(
            user_url,
            headers={**USER_AGENT_HEADERS, "Accept": "application/json"},
            timeout=REQUEST_TIMEOUT,
        )
    except requests.RequestException as exc:
        raise GameFetchError(f"Lichess network error for '{clean_user}': {exc}") from exc

    if resp.status_code == 404:
        raise GameFetchError(f"Lichess user '{clean_user}' not found (404).")
    if resp.status_code != 200:
        raise GameFetchError(f"Lichess API returned HTTP {resp.status_code}.")

    data = resp.json()
    perfs = data.get("perfs", {})
    count_block = data.get("count", {})
    total_all = max(1, int(count_block.get("all", 0)))
    overall_wins = int(count_block.get("win", 0))
    overall_losses = int(count_block.get("loss", 0))
    overall_draws = int(count_block.get("draw", 0))
    overall_wr = _calc_win_rate(overall_wins, overall_wins + overall_losses + overall_draws)
    total_playtime_min = round(int(data.get("playTime", {}).get("total", 0)) / 60.0, 1)

    mode_specs = [
        ("rapid", "Rapid", "Lichess_Rapid"),
        ("blitz", "Blitz", "Lichess_Blitz"),
        ("bullet", "Bullet", "Lichess_Bullet"),
        ("puzzle", "Puzzles", "Lichess_Tactics"),
    ]

    # Sum games across tracked perfs for proportional playtime attribution
    perf_games_sum = sum(int(perfs.get(k, {}).get("games", 0)) for k, _, _ in mode_specs)
    modes_added = 0

    for api_key, label, mode_key in mode_specs:
        p = perfs.get(api_key)
        if not p:
            continue
        games_cnt = int(p.get("games", 0))
        rating = int(p.get("rating", 0))
        if games_cnt == 0 and rating == 0:
            continue

        # Approximate mode wins/losses using user's overall win/loss/draw ratio
        if api_key == "puzzle":
            # Puzzle rating reflects tactical accuracy
            est_wr = round(min(82.0, max(42.0, (rating - 800) / 30.0)), 1)
            est_wins = int(round(games_cnt * (est_wr / 100.0)))
            est_losses = max(0, games_cnt - est_wins)
            est_draws = 0
        else:
            est_wr = overall_wr if overall_wr > 0 else 50.0
            win_ratio = overall_wins / total_all
            loss_ratio = overall_losses / total_all
            est_wins = int(round(games_cnt * win_ratio))
            est_losses = int(round(games_cnt * loss_ratio))
            est_draws = max(0, games_cnt - est_wins - est_losses)
            if est_wins + est_losses + est_draws == 0 and games_cnt > 0:
                est_wins = games_cnt // 2
                est_losses = games_cnt - est_wins

        share = (games_cnt / perf_games_sum) if perf_games_sum > 0 else 0.25
        mode_minutes = round(total_playtime_min * share, 1)
        mastery_pct = _calc_mode_mastery(est_wins, games_cnt, est_wr, rating, is_moba=False)

        mode_map.put(
            mode_key,
            ModeStats(
                game="Lichess",
                mode_name=label,
                mode_key=mode_key,
                wins=est_wins,
                losses=est_losses,
                draws=est_draws,
                total_matches=games_cnt,
                playtime_minutes=mode_minutes,
                win_rate=est_wr,
                rating=rating,
                mastery_pct=mastery_pct,
            ),
        )
        modes_added += 1

    # Fetch recent 10 NDJSON games for real timestamps & match history
    try:
        g_resp = requests.get(
            games_url,
            headers={**USER_AGENT_HEADERS, "Accept": "application/x-ndjson"},
            timeout=REQUEST_TIMEOUT,
        )
        if g_resp.status_code == 200 and g_resp.text.strip():
            target_lower = clean_user.lower()
            for line in g_resp.text.strip().splitlines():
                if not line.strip():
                    continue
                g = json.loads(line)
                created_ms = int(g.get("createdAt", 0))
                last_ms = int(g.get("lastMoveAt", created_ms))
                end_ts = max(created_ms, last_ms) // 1000
                dur_min = round(max(1.0, min(45.0, (last_ms - created_ms) / 60000.0)), 1)

                players = g.get("players", {})
                w_info = players.get("white", {})
                b_info = players.get("black", {})
                w_name = str(w_info.get("user", {}).get("name", "White"))
                b_name = str(b_info.get("user", {}).get("name", "Black"))

                is_white = w_name.lower() == target_lower
                my_color = "white" if is_white else "black"
                me_info = w_info if is_white else b_info
                opp_info = b_info if is_white else w_info
                opp_name = b_name if is_white else w_name

                winner = g.get("winner")
                if winner is None:
                    outcome = "DRAW"
                elif winner == my_color:
                    outcome = "WIN"
                else:
                    outcome = "LOSS"

                speed = str(g.get("speed", g.get("perf", "blitz"))).capitalize()
                match_obj = {
                    "game": "Lichess",
                    "mode": speed,
                    "result": outcome,
                    "rating": int(me_info.get("rating", 0)),
                    "opponent": opp_name,
                    "detail": f"vs {opp_name} ({opp_info.get('rating', '?')})",
                    "duration_minutes": dur_min,
                    "timestamp": end_ts,
                    "played_at": _format_iso_utc(end_ts),
                    "url": f"https://lichess.org/{g.get('id', '')}",
                }
                raw_matches_for_timeframes.append(match_obj)
                match_stack.push(match_obj)
    except (requests.RequestException, ValueError):
        pass

    return {
        "game": "Lichess",
        "username": data.get("username", clean_user),
        "modes_synced": modes_added,
    }


def fetch_opendota(
    account_id: str,
    mode_map: CustomHashMap,
    match_stack: MatchStack,
    raw_matches_for_timeframes: list[dict[str, Any]],
) -> dict[str, Any]:
    """Fetch Dota 2 player stats, W/L totals, and recentMatches from OpenDota."""
    clean_id = account_id.strip()
    if not clean_id.isdigit():
        raise GameFetchError(f"Dota 2 account ID '{clean_id}' must be numeric (32-bit Steam32 ID).")

    profile_url = f"https://api.opendota.com/api/players/{clean_id}"
    wl_url = f"https://api.opendota.com/api/players/{clean_id}/wl"
    recent_url = f"https://api.opendota.com/api/players/{clean_id}/recentMatches"

    try:
        p_resp = requests.get(profile_url, headers=USER_AGENT_HEADERS, timeout=REQUEST_TIMEOUT)
    except requests.RequestException as exc:
        raise GameFetchError(f"OpenDota network error for ID '{clean_id}': {exc}") from exc

    if p_resp.status_code == 404:
        raise GameFetchError(f"Dota 2 player '{clean_id}' not found (404).")
    if p_resp.status_code != 200:
        raise GameFetchError(f"OpenDota API returned HTTP {p_resp.status_code}.")

    profile_data = p_resp.json()
    if not profile_data.get("profile"):
        raise GameFetchError(f"Dota 2 player '{clean_id}' profile not found or private.")

    try:
        wl_resp = requests.get(wl_url, headers=USER_AGENT_HEADERS, timeout=REQUEST_TIMEOUT)
        recent_resp = requests.get(recent_url, headers=USER_AGENT_HEADERS, timeout=REQUEST_TIMEOUT)
    except requests.RequestException as exc:
        raise GameFetchError(f"OpenDota match fetch failed for '{clean_id}': {exc}") from exc

    if wl_resp.status_code != 200:
        raise GameFetchError(f"OpenDota W/L endpoint returned HTTP {wl_resp.status_code} for '{clean_id}'.")

    wl_data = wl_resp.json()
    wins = int(wl_data.get("win", 0))
    losses = int(wl_data.get("lose", 0))
    total = wins + losses
    wr = _calc_win_rate(wins, total)

    recent_matches = recent_resp.json() if recent_resp.status_code == 200 else []
    if not isinstance(recent_matches, list):
        recent_matches = []

    avg_dur_min = 38.0
    if recent_matches:
        durations = [int(m.get("duration", 0)) for m in recent_matches if int(m.get("duration", 0)) > 0]
        if durations:
            avg_dur_min = round((sum(durations) / len(durations)) / 60.0, 1)

    total_playtime_min = round(total * avg_dur_min, 1)
    mmr_est = int(profile_data.get("mmr_estimate", {}).get("estimate") or 0)
    mastery_pct = _calc_mode_mastery(wins, total, wr, mmr_est, is_moba=True)

    mode_map.put(
        "Dota2_MOBA",
        ModeStats(
            game="Dota 2",
            mode_name="MOBA",
            mode_key="Dota2_MOBA",
            wins=wins,
            losses=losses,
            draws=0,
            total_matches=total,
            playtime_minutes=total_playtime_min,
            win_rate=wr,
            rating=mmr_est,
            mastery_pct=mastery_pct,
        ),
    )

    for m in recent_matches[:15]:
        start_ts = int(m.get("start_time", 0))
        dur_sec = int(m.get("duration", 0))
        end_ts = start_ts + dur_sec
        dur_min = round(max(1.0, dur_sec / 60.0), 1)
        slot = int(m.get("player_slot", 0))
        radiant_win = bool(m.get("radiant_win", False))
        is_radiant = slot < 128
        won = (is_radiant and radiant_win) or (not is_radiant and not radiant_win)
        k = int(m.get("kills", 0))
        d = int(m.get("deaths", 0))
        a = int(m.get("assists", 0))
        hero_id = int(m.get("hero_id", 0))

        match_obj = {
            "game": "Dota 2",
            "mode": "All Pick / Ranked",
            "result": "WIN" if won else "LOSS",
            "rating": mmr_est,
            "opponent": f"Hero #{hero_id}",
            "detail": f"Hero #{hero_id} • {k}/{d}/{a} KDA",
            "duration_minutes": dur_min,
            "timestamp": end_ts,
            "played_at": _format_iso_utc(end_ts),
            "url": f"https://www.opendota.com/matches/{m.get('match_id', '')}",
        }
        raw_matches_for_timeframes.append(match_obj)
        match_stack.push(match_obj)

    persona = profile_data.get("profile", {}).get("personaname", clean_id)
    return {
        "game": "Dota 2",
        "username": str(persona),
        "modes_synced": 1,
    }


def _build_timeframe_bucket(matches: list[dict[str, Any]], window_seconds: int, now_ts: int, label: str, num_bars: int) -> dict[str, Any]:
    """Aggregate real matches inside `[now_ts - window_seconds, now_ts]` plus bar buckets."""
    cutoff = now_ts - window_seconds
    in_window = [m for m in matches if m.get("timestamp", 0) >= cutoff]

    count = len(in_window)
    wins = sum(1 for m in in_window if m.get("result") == "WIN")
    minutes = round(sum(float(m.get("duration_minutes", 0.0)) for m in in_window), 1)
    win_rate = round((wins / count) * 100.0, 1) if count > 0 else 0.0

    # Build chronological sub-buckets for the Activity Bar Chart
    bucket_span = window_seconds / num_bars
    bars: list[dict[str, Any]] = []
    for i in range(num_bars):
        b_start = cutoff + i * bucket_span
        b_end = cutoff + (i + 1) * bucket_span
        b_matches = [
            m for m in in_window
            if b_start <= m.get("timestamp", 0) < (b_end + (1 if i == num_bars - 1 else 0))
        ]
        b_mins = round(sum(float(m.get("duration_minutes", 0.0)) for m in b_matches), 1)
        b_wins = sum(1 for m in b_matches if m.get("result") == "WIN")

        if label == "today":
            dt = datetime.fromtimestamp(b_end, tz=timezone.utc)
            b_label = dt.strftime("%H:00")
        elif label == "weekly":
            dt = datetime.fromtimestamp(b_end - 1, tz=timezone.utc)
            b_label = dt.strftime("%a")
        else:
            b_label = f"W{i + 1}" if num_bars <= 5 else f"D{(i + 1) * 5}"

        bars.append({
            "label": b_label,
            "matches": len(b_matches),
            "wins": b_wins,
            "minutes": b_mins,
        })

    return {
        "matches_played": count,
        "wins": wins,
        "win_rate": win_rate,
        "minutes_played": minutes,
        "bars": bars,
    }


def aggregate_timeframes(matches: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute Today (24h), Weekly (7d), and Monthly (30d) real match analytics."""
    now_ts = int(time.time())
    return {
        "today": _build_timeframe_bucket(matches, SECONDS_DAY, now_ts, "today", 6),
        "weekly": _build_timeframe_bucket(matches, SECONDS_WEEK, now_ts, "weekly", 7),
        "monthly": _build_timeframe_bucket(matches, SECONDS_MONTH, now_ts, "monthly", 6),
    }


def run_sync_pipeline(
    chess_username: Optional[str] = None,
    lichess_username: Optional[str] = None,
    dota_account_id: Optional[str] = None,
) -> dict[str, Any]:
    """
    Queue non-empty game targets in `SyncQueue`, execute them sequentially in FIFO
    order, populate `CustomHashMap` and `MatchStack`, and compute real timeframes.
    """
    queue = SyncQueue()
    if chess_username and chess_username.strip():
        queue.enqueue(SyncJob("chess", chess_username.strip()))
    if lichess_username and lichess_username.strip():
        queue.enqueue(SyncJob("lichess", lichess_username.strip()))
    if dota_account_id and dota_account_id.strip():
        queue.enqueue(SyncJob("dota", dota_account_id.strip()))

    if queue.is_empty():
        raise GameFetchError("Please provide at least one game username or ID to sync.")

    mode_map = CustomHashMap(initial_capacity=17)
    match_stack = MatchStack()
    raw_matches_for_timeframes: list[dict[str, Any]] = []
    synced_games: list[dict[str, Any]] = []
    warnings: list[str] = []

    def _execute_job(job: SyncJob) -> None:
        try:
            if job.game_key == "chess":
                synced_games.append(
                    fetch_chesscom(job.identifier, mode_map, match_stack, raw_matches_for_timeframes)
                )
            elif job.game_key == "lichess":
                synced_games.append(
                    fetch_lichess(job.identifier, mode_map, match_stack, raw_matches_for_timeframes)
                )
            elif job.game_key == "dota":
                synced_games.append(
                    fetch_opendota(job.identifier, mode_map, match_stack, raw_matches_for_timeframes)
                )
        except GameFetchError as exc:
            warnings.append(str(exc))

    queue.execute_all(_execute_job)

    if not synced_games:
        raise GameFetchError(" ".join(warnings) if warnings else "No game profiles could be synced.")

    # Sort cross-game MatchStack chronologically so newest match is at the top (no built-in sort!)
    match_stack.sort_stack(key_fn=lambda m: m.get("timestamp", 0))
    timeframes = aggregate_timeframes(raw_matches_for_timeframes)

    return {
        "mode_map": mode_map,
        "match_stack": match_stack,
        "synced_games": synced_games,
        "warnings": warnings,
        "timeframes": timeframes,
    }
