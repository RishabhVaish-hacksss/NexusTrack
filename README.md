# NexusTrack

**Cross-Game Mastery, Skill Analytics, and Global Anonymous Leaderboard** — a lightweight Chrome Extension (Manifest V3) backed by Python FastAPI, 100% live keyless public gaming APIs, and pure custom Data Structures built from scratch (CSM228 syllabus).

---

## Architecture Overview

- **Frontend (`extension/`)**: Manifest V3 Chrome Extension using pure HTML/CSS/Vanilla JS, HTML5 `<canvas>` activity bar charts, and a custom `<svg>` 5-axis Pentagon Skill Radar Chart with zero external CDN dependencies.
- **Backend (`backend/`)**: FastAPI server integrating live keyless public APIs:
  - **Chess.com Public API**: Career Rapid/Blitz/Bullet stats + latest monthly archive timestamps.
  - **Lichess.org Public API**: Career profile, playtime, Rapid/Blitz/Bullet/Puzzle ratings + recent 10 NDJSON games.
  - **OpenDota Public API**: Dota 2 profile, Win/Loss totals, and `recentMatches` KDA & duration timestamps.
- **Custom DSA Engine (`backend/dsa/`)**: Pure Python implementations with zero built-in shortcuts (`dict` inside `CustomHashMap`, `set` inside `CustomHashSet`, `heapq` inside `MaxHeap`, or `.sort()`/`sorted()` for ranking).

---

## CSM228 Syllabus Mapping (`backend/dsa/`)

| Unit | File | Custom Data Structure | Role in NexusTrack |
| :--- | :--- | :--- | :--- |
| **Unit I** | `stack.py` | Node-based LIFO `MatchStack` + recursive `sort_stack()` & `delete_middle()` | Stores cross-game recent matches (newest on top) |
| **Unit II** | `queue_sync.py` | Node-based FIFO `SyncQueue` + `reverse_recursive()` | Schedules & executes live API sync jobs only for non-empty IDs |
| **Unit III** | `custom_hashmap.py` | `CustomHashMap` (Polynomial Rolling Hash + Separate Chaining + Load-Factor Resize > 0.75) | Maps `Game_Mode` keys to `ModeStats` analytics |
| **Unit IV** | `bst_and_set.py` | `BadgeBST` + `CustomHashSet` | Evaluates Mastery Score rank tiers & deduplicates Achievement Badges |
| **Unit V** | `max_heap.py` | 0-indexed array `MaxHeap` (`_heapify_up`, `_heapify_down`, `get_top_k`, `get_kth_largest`) | Ranks anonymous global leaderboard players & computes percentile |
| **Unit VI** | `skill_graph.py` | Weighted Adjacency List `SkillGraph` (BFS + DFS traversals) | Propagates game/mode mastery into 5 Core Gamer Skills & 3 insights |

---

## Setup & Installation

### 1. Start the Backend Server (Windows)
Double-click `start_server.bat` in the project root. It automatically locates Python, installs dependencies from `backend/requirements.txt` if needed, and starts FastAPI on `http://127.0.0.1:8000`.

Or run manually from `backend/`:
```bash
pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Verify the server is running by visiting `http://127.0.0.1:8000/health` (or `http://127.0.0.1:8000/docs` for Swagger API docs).

### 2. Load the Chrome Extension
1. Open `chrome://extensions/` in Google Chrome (or Edge/Brave).
2. Enable **Developer mode** (toggle in the top-right corner).
3. Click **Load unpacked** and select the `NexusTrack/extension/` folder.
4. Pin **NexusTrack** to your Chrome toolbar for quick access.

---

## How to Use It

1. **Check Server Status**
   - Click the **NexusTrack** icon in your Chrome toolbar.
   - The status pill in the top-right shows **Connected** when the local FastAPI backend is running, or **Offline** / **Offline (Cached View)** if the server is stopped.
2. **Enter Your Anonymous Alias & Game IDs**
   - Pick any anonymous display alias (e.g., `NightStalker#07`).
   - Enter **1, 2, or all 3** game accounts (leave any unused field blank):
     - **Chess.com**: Username (default testable ID: `viditchess`)
     - **Lichess**: Username (default testable ID: `DrNykterstein`)
     - **Dota 2 ID**: Numeric 32-bit Steam32 Account ID (default testable ID: `105248644`)
3. **Sync Mastery**
   - Click **⚡ Sync Mastery**. NexusTrack fetches your live stats and switches the popup to a compact summary card showing your **Mastery Score**, **Global Rank**, **Rank Tier**, **Top Skill**, and **Today / 7 Days / 30 Days** playtime.
   - To update accounts later, click **✎ Edit Accounts** in the popup; click **Reset** to clear cached extension storage.
4. **Explore the Full Analytics Dashboard**
   - Click **Open Full Dashboard & Global Leaderboard ↗** from the popup to view:
     - **Gamer Banner & Tier Progress**: Current rank badge, points needed for the next tier, and unlocked achievement badges.
     - **Activity Overview**: Interactive **Today / Weekly / Monthly** bar charts (automatically opens on a populated timeframe) with matches played, win rate, and time played.
     - **Cross-Game Mode Mastery**: Individual cards for Rapid, Blitz, Bullet, Puzzles, and Dota 2 MOBA.
     - **Core Skill Pentagon & Insights**: 5-axis skill radar chart (`Strategic Foresight`, `Decision Speed`, `Tactical Precision`, `Focus & Endurance`, `Adaptability`) with 3 personalized takeaways.
     - **Recent Match History & Global Anonymous Leaderboard**: Chronological match feed and live global rankings highlighting your anonymous row.

---

## Running Unit Tests

Run the custom DSA unit tests from the `NexusTrack/` root directory:
```bash
pytest backend/tests/test_dsa.py -v
```
