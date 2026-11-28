# NexusTrack

**NexusTrack** is a lightweight cross-game mastery tracker, skill analytics engine, and global anonymous leaderboard packaged as a Chrome Extension (Manifest V3) backed by a Python FastAPI service. It aggregates live player statistics from Chess.com, Lichess, and Dota 2 using keyless public APIs—zero external JS CDNs, zero API keys required.

---

## Key Features

- **Multi-Platform Live Sync:** Connects any combination of **Chess.com**, **Lichess.org**, and **Dota 2 (OpenDota)** accounts (1, 2, or all 3 simultaneously).
- **Timeframe Activity Analytics:** Aggregates real match timestamps into **Today (24h)**, **Weekly (7d)**, and **Monthly (30d)** activity windows with HTML5 `<canvas>` bar charts and automatic smart-tab selection.
- **Cross-Game Mode Mastery:** Tracks per-mode ratings, win rates, match volume, playtime, and mastery percentages across Rapid, Blitz, Bullet, Puzzles, and MOBA modes.
- **5-Axis Skill Pentagon & Insights:** Models cross-game skill transfer into normalized `0–100` scores (`Strategic Foresight`, `Decision Speed`, `Tactical Precision`, `Focus & Endurance`, `Adaptability`) rendered as a pure SVG radar chart alongside personalized insights.
- **Rank Tiers, Achievements & Global Leaderboard:** Assigns mastery rank tiers (`Bronze Rookie` through `Nexus Legend`), deduplicates achievement badges, and ranks anonymous player aliases globally.
- **Compact Offline-Resilient Extension UI:** Stays compact (`360px` wide) with cached `chrome.storage.local` views and live backend health checks (`1.5s` timeout).

---

## System Architecture

```text
NexusTrack/
├── start_server.bat              # Portable Windows launcher for the FastAPI backend
├── README.md
├── backend/
│   ├── main.py                   # FastAPI application & REST endpoints
│   ├── game_fetcher.py           # Keyless Chess.com, Lichess & OpenDota API clients
│   ├── leaderboard_db.json       # Pre-seeded anonymous global player standings
│   ├── requirements.txt
│   ├── dsa/                      # Custom analytics & ranking engine
│   └── tests/test_dsa.py         # Pytest suite for core engine structures
└── extension/
    ├── manifest.json             # Chrome Manifest V3 configuration
    ├── popup.html / .css / .js   # Compact extension popup & account manager
    └── dashboard.html / .css / .js # Full analytics dashboard & charts
```

---

## Core Analytics Engine (`backend/dsa/`)

The backend processes player telemetry using purpose-built data structures:

- **`MatchStack` (`stack.py`):** Node-based LIFO stack storing cross-game match history chronologically (newest match on top) with recursive ordering (`sort_stack`) and `delete_middle` utilities.
- **`SyncQueue` (`queue_sync.py`):** Node-based FIFO job queue that schedules and sequentially executes live API fetches only for the game IDs supplied by the user.
- **`CustomHashMap` (`custom_hashmap.py`):** Separate-chaining hash table with polynomial rolling hashing and dynamic prime-capacity resizing (load factor `> 0.75`), mapping `Game_Mode` keys to `ModeStats`.
- **`BadgeBST` & `CustomHashSet` (`bst_and_set.py`):** Binary Search Tree evaluating current and next Mastery Score rank tiers (`0` to `4000+`), paired with a separate-chaining `CustomHashSet` for duplicate-free achievement badges.
- **`MaxHeap` (`max_heap.py`):** 0-indexed binary max-heap supporting top-K extraction, k-th largest queries, and global rank/percentile calculation for the anonymous leaderboard.
- **`SkillGraph` (`skill_graph.py`):** Weighted directed adjacency-list graph propagating active game/mode performance into 5 core gamer skills via BFS/DFS traversals and generating 3 data-backed insights.

---

## REST API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Service metadata (`{"service": "NexusTrack Engine", "status": "online", "docs": "/docs"}`) |
| `GET` | `/health` | Backend health check and total ranked player count |
| `POST` | `/api/sync` | Syncs 1–3 live game accounts and returns mastery score, tiers, timeframes, skills, recent matches, and leaderboard |
| `GET` | `/api/leaderboard` | Returns top-K anonymous leaderboard rankings and optional `alias` standing |

---

## Local Setup

### Windows (One-Click Launcher)
Double-click `start_server.bat` from the repository root. It detects Python automatically (`%LOCALAPPDATA%\Programs\Python\Python313\python.exe`, `py -3`, or `python`), installs dependencies if missing, and starts Uvicorn on `http://127.0.0.1:8000`.

### Cross-Platform Manual Setup (Windows / macOS / Linux)
```bash
cd backend
python -m pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Verify the API at `http://127.0.0.1:8000/health` or inspect interactive docs at `http://127.0.0.1:8000/docs`.

---

## Chrome / Edge Extension Setup (Manifest V3)

1. Open `chrome://extensions/` (or `edge://extensions/`).
2. Enable **Developer mode** in the top-right corner.
3. Click **Load unpacked** and select the `NexusTrack/extension/` directory.
4. Pin **NexusTrack** to your browser toolbar.

### Using the Extension
1. Click the **NexusTrack** toolbar icon and confirm the status badge reads **Connected**.
2. Enter an anonymous alias (e.g., `NightStalker#07`) and any combination of **Chess.com**, **Lichess**, and **Dota 2** (numeric Steam32 ID) accounts—testable defaults are pre-filled.
3. Click **Sync Mastery** to fetch live data and view the compact mastery summary. Use **Edit Accounts** to update IDs or **Reset** to clear local storage.
4. Click **Open Full Dashboard & Global Leaderboard** to inspect interactive activity charts, per-mode mastery cards, the 5-axis Skill Pentagon, match history, and global rankings.

---

## Running Tests

Run the unit test suite from the repository root:

```bash
pytest backend/tests/test_dsa.py -v
```
