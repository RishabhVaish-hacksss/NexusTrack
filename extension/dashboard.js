const API_BASE = "http://127.0.0.1:8000";

let currentData = null;
let currentTimeframe = "today";
let isServerOnline = false;
let isSyncing = false;

const emptyState = document.getElementById("empty-state");
const dashboardMain = document.getElementById("dashboard-main");
const refreshBtn = document.getElementById("refresh-btn");
const quickDemoBtn = document.getElementById("quick-demo-btn");
const lastSyncedLabel = document.getElementById("last-synced-label");
const statusPill = document.getElementById("server-status");
const statusText = document.getElementById("status-text");

function updateServerUiState() {
  const hasCached = Boolean(currentData);
  if (isServerOnline) {
    statusPill.className = "status-pill status-online";
    statusText.textContent = "Connected";
    statusPill.title = "Backend online at http://127.0.0.1:8000";
    if (!isSyncing) {
      refreshBtn.disabled = false;
      refreshBtn.title = "Re-sync live game profiles";
      quickDemoBtn.disabled = false;
      quickDemoBtn.title = "Sync sample pro profiles";
    }
  } else {
    if (hasCached) {
      statusPill.className = "status-pill status-cached-offline";
      statusText.textContent = "Offline (Cached View)";
      statusPill.title = "Backend server stopped. Showing cached analytics; run start_server.bat to refresh.";
    } else {
      statusPill.className = "status-pill status-offline";
      statusText.textContent = "Offline";
      statusPill.title = "Backend server offline. Run start_server.bat on 127.0.0.1:8000.";
    }
    refreshBtn.disabled = true;
    refreshBtn.title = "Backend server is offline. Run start_server.bat to enable syncing.";
    quickDemoBtn.disabled = true;
    quickDemoBtn.title = "Backend server is offline. Run start_server.bat to enable syncing.";
  }
}

async function checkServerHealth() {
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 1500);
    const res = await fetch(`${API_BASE}/health`, {
      signal: controller.signal,
      cache: "no-store",
    });
    clearTimeout(timer);
    isServerOnline = res.ok;
  } catch (_) {
    isServerOnline = false;
  }
  updateServerUiState();
  return isServerOnline;
}

function pickSmartTimeframe(timeframes) {
  if (!timeframes) return "monthly";
  if ((timeframes.today?.matches_played || 0) > 0) return "today";
  if ((timeframes.weekly?.matches_played || 0) > 0) return "weekly";
  return "monthly";
}

function formatDuration(minutes) {
  if (!minutes || minutes <= 0) return "0m";
  if (minutes < 60) return `${Math.round(minutes)}m`;
  return `${(minutes / 60).toFixed(1)}h`;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function drawActivityChart(tfData, tfKey) {
  const canvas = document.getElementById("activity-canvas");
  const ctx = canvas.getContext("2d");
  const dpr = window.devicePixelRatio || 1;
  const displayWidth = canvas.clientWidth || 720;
  const displayHeight = 220;

  canvas.width = displayWidth * dpr;
  canvas.height = displayHeight * dpr;
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, displayWidth, displayHeight);

  const bars = (tfData && tfData.bars) || [];
  const pad = { top: 24, right: 20, bottom: 34, left: 38 };
  const plotW = displayWidth - pad.left - pad.right;
  const plotH = displayHeight - pad.top - pad.bottom;

  const maxMinutes = Math.max(10, ...bars.map((b) => b.minutes || 0));

  // Horizontal gridlines
  ctx.strokeStyle = "rgba(148, 163, 184, 0.14)";
  ctx.lineWidth = 1;
  ctx.font = "11px Segoe UI, sans-serif";
  ctx.fillStyle = "#94a3b8";
  ctx.textAlign = "right";

  for (let i = 0; i <= 4; i++) {
    const y = pad.top + (plotH * i) / 4;
    const val = Math.round(maxMinutes * (1 - i / 4));
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(displayWidth - pad.right, y);
    ctx.stroke();
    ctx.fillText(`${val}m`, pad.left - 6, y + 4);
  }

  if (bars.length === 0) return;

  const slotW = plotW / bars.length;
  const barW = Math.min(48, slotW * 0.56);

  bars.forEach((b, idx) => {
    const x = pad.left + idx * slotW + (slotW - barW) / 2;
    const mins = b.minutes || 0;
    const barH = mins > 0 ? Math.max(4, (mins / maxMinutes) * plotH) : 3;
    const y = pad.top + plotH - barH;

    const grad = ctx.createLinearGradient(x, y, x, pad.top + plotH);
    if (mins > 0) {
      grad.addColorStop(0, "#22d3ee");
      grad.addColorStop(1, "#8b5cf6");
    } else {
      grad.addColorStop(0, "rgba(148, 163, 184, 0.22)");
      grad.addColorStop(1, "rgba(148, 163, 184, 0.08)");
    }

    ctx.fillStyle = grad;
    const r = Math.min(6, barW / 2, barH / 2);
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.lineTo(x + barW - r, y);
    ctx.quadraticCurveTo(x + barW, y, x + barW, y + r);
    ctx.lineTo(x + barW, pad.top + plotH);
    ctx.lineTo(x, pad.top + plotH);
    ctx.lineTo(x, y + r);
    ctx.quadraticCurveTo(x, y, x + r, y);
    ctx.closePath();
    ctx.fill();

    // Top value label when > 0
    if (mins > 0) {
      ctx.fillStyle = "#e2e8f0";
      ctx.textAlign = "center";
      ctx.font = "600 11px Segoe UI, sans-serif";
      ctx.fillText(`${b.matches}g`, x + barW / 2, y - 6);
    }

    // X-axis label
    ctx.fillStyle = "#94a3b8";
    ctx.textAlign = "center";
    ctx.font = "11px Segoe UI, sans-serif";
    ctx.fillText(b.label, x + barW / 2, displayHeight - 10);
  });

  const caption = document.getElementById("activity-note");
  const windowLabel = tfKey === "today" ? "last 24 hours" : tfKey === "weekly" ? "last 7 days" : "last 30 days";
  if ((tfData.matches_played || 0) === 0) {
    caption.textContent = `0 live matches recorded in the ${windowLabel}. Switch timeframes or review Recent Matches below.`;
  } else {
    caption.textContent = `Minutes & games played across the ${windowLabel} (UTC).`;
  }
}

function renderActivity(tfKey) {
  if (!currentData || !currentData.timeframes) return;
  currentTimeframe = tfKey;
  const tfData = currentData.timeframes[tfKey] || { matches_played: 0, win_rate: 0, minutes_played: 0, bars: [] };

  document.getElementById("act-matches").textContent = (tfData.matches_played || 0).toLocaleString();
  document.getElementById("act-wr").textContent = `${tfData.win_rate || 0}%`;
  document.getElementById("act-time").textContent = formatDuration(tfData.minutes_played || 0);

  document.querySelectorAll(".toggle-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tf === tfKey);
  });

  drawActivityChart(tfData, tfKey);
}

function renderRadarSVG(skills) {
  const svg = document.getElementById("skill-radar-svg");
  while (svg.firstChild) svg.removeChild(svg.firstChild);

  const ns = "http://www.w3.org/2000/svg";
  const cx = 260;
  const cy = 185;
  const radius = 104;
  const axes = skills && skills.length === 5
    ? skills
    : [
        { skill: "Strategic Foresight", score: 0 },
        { skill: "Decision Speed", score: 0 },
        { skill: "Tactical Precision", score: 0 },
        { skill: "Focus & Endurance", score: 0 },
        { skill: "Adaptability", score: 0 },
      ];

  const defs = document.createElementNS(ns, "defs");
  const grad = document.createElementNS(ns, "linearGradient");
  grad.setAttribute("id", "radarGrad");
  grad.setAttribute("x1", "0%");
  grad.setAttribute("y1", "0%");
  grad.setAttribute("x2", "100%");
  grad.setAttribute("y2", "100%");
  const stop1 = document.createElementNS(ns, "stop");
  stop1.setAttribute("offset", "0%");
  stop1.setAttribute("stop-color", "#22d3ee");
  stop1.setAttribute("stop-opacity", "0.45");
  const stop2 = document.createElementNS(ns, "stop");
  stop2.setAttribute("offset", "100%");
  stop2.setAttribute("stop-color", "#8b5cf6");
  stop2.setAttribute("stop-opacity", "0.45");
  grad.appendChild(stop1);
  grad.appendChild(stop2);
  defs.appendChild(grad);
  svg.appendChild(defs);

  const angleFor = (idx) => -Math.PI / 2 + (idx * 2 * Math.PI) / 5;

  // Concentric pentagon grid rings
  [0.2, 0.4, 0.6, 0.8, 1.0].forEach((scale) => {
    const pts = axes.map((_, i) => {
      const a = angleFor(i);
      const x = cx + Math.cos(a) * radius * scale;
      const y = cy + Math.sin(a) * radius * scale;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });
    const poly = document.createElementNS(ns, "polygon");
    poly.setAttribute("points", pts.join(" "));
    poly.setAttribute("fill", "none");
    poly.setAttribute("stroke", scale === 1.0 ? "rgba(148,163,184,0.32)" : "rgba(148,163,184,0.16)");
    poly.setAttribute("stroke-width", "1");
    svg.appendChild(poly);
  });

  // Spokes + Axis Labels
  axes.forEach((ax, i) => {
    const a = angleFor(i);
    const ex = cx + Math.cos(a) * radius;
    const ey = cy + Math.sin(a) * radius;

    const line = document.createElementNS(ns, "line");
    line.setAttribute("x1", cx);
    line.setAttribute("y1", cy);
    line.setAttribute("x2", ex.toFixed(1));
    line.setAttribute("y2", ey.toFixed(1));
    line.setAttribute("stroke", "rgba(148,163,184,0.2)");
    line.setAttribute("stroke-width", "1");
    svg.appendChild(line);

    const lx = cx + Math.cos(a) * (radius + 22);
    const ly = cy + Math.sin(a) * (radius + 22);
    const label = document.createElementNS(ns, "text");
    label.setAttribute("x", lx.toFixed(1));
    label.setAttribute("y", ly.toFixed(1));
    label.setAttribute("text-anchor", Math.abs(Math.cos(a)) < 0.2 ? "middle" : Math.cos(a) > 0 ? "start" : "end");
    label.setAttribute("dominant-baseline", "middle");
    label.setAttribute("fill", "#cbd5e1");
    label.setAttribute("font-size", "11.5");
    label.setAttribute("font-weight", "600");
    label.textContent = `${ax.skill} (${ax.score})`;
    svg.appendChild(label);
  });

  // Data Polygon
  const dataPoints = axes.map((ax, i) => {
    const a = angleFor(i);
    const r = radius * Math.max(0.05, Math.min(1, (ax.score || 0) / 100));
    return [cx + Math.cos(a) * r, cy + Math.sin(a) * r];
  });

  const dataPoly = document.createElementNS(ns, "polygon");
  dataPoly.setAttribute("points", dataPoints.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" "));
  dataPoly.setAttribute("fill", "url(#radarGrad)");
  dataPoly.setAttribute("stroke", "#22d3ee");
  dataPoly.setAttribute("stroke-width", "2.4");
  svg.appendChild(dataPoly);

  dataPoints.forEach(([px, py]) => {
    const dot = document.createElementNS(ns, "circle");
    dot.setAttribute("cx", px.toFixed(1));
    dot.setAttribute("cy", py.toFixed(1));
    dot.setAttribute("r", "4.2");
    dot.setAttribute("fill", "#22d3ee");
    dot.setAttribute("stroke", "#080c15");
    dot.setAttribute("stroke-width", "1.5");
    svg.appendChild(dot);
  });
}

function renderDashboard(data, autoPickTab = true) {
  currentData = data;
  emptyState.classList.add("hidden");
  dashboardMain.classList.remove("hidden");
  updateServerUiState();

  // 1. Hero Banner
  document.getElementById("hero-alias").textContent = data.alias || "NightStalker#07";
  const rankInfo = data.rank_info || {};
  const tierBadge = document.getElementById("hero-tier-badge");
  tierBadge.textContent = rankInfo.current_tier || "Bronze Rookie";
  if (rankInfo.color_hex) {
    tierBadge.style.color = rankInfo.color_hex;
    tierBadge.style.borderColor = rankInfo.color_hex;
  }

  const summary = data.summary || {};
  document.getElementById("hero-games-line").textContent =
    `Connected: ${(summary.games_connected || []).join(", ")} • ${(summary.total_playtime_hours || 0).toLocaleString()} hrs total`;

  const nextTier = rankInfo.next_tier;
  document.getElementById("tier-progress-label").textContent = nextTier
    ? `Progress to ${nextTier} (${rankInfo.next_threshold} pts)`
    : "Maximum Tier Reached — Nexus Legend";
  document.getElementById("tier-points-left").textContent = nextTier
    ? `${rankInfo.points_to_next} pts needed`
    : "Maxed";
  document.getElementById("tier-progress-fill").style.width = `${rankInfo.progress_pct || 0}%`;

  const badgesRow = document.getElementById("achievements-row");
  badgesRow.innerHTML = "";
  (data.achievements || []).forEach((badge) => {
    const chip = document.createElement("span");
    chip.className = "achievement-chip";
    chip.textContent = badge;
    badgesRow.appendChild(chip);
  });

  document.getElementById("hero-score").textContent = Math.round(data.mastery_score || 0).toLocaleString();
  document.getElementById("hero-career-stats").textContent =
    `${(summary.total_matches || 0).toLocaleString()} matches • ${summary.overall_win_rate || 0}% WR`;
  document.getElementById("hero-rank").textContent = `#${data.global_rank || "-"}`;
  const topPct = data.global_rank
    ? ((data.global_rank / Math.max(1, data.total_players || 1)) * 100).toFixed(1)
    : "100.0";
  document.getElementById("hero-percentile").textContent =
    `Top ${topPct}% of ${data.total_players || 0}`;

  // 2. Activity Overview (Smart default timeframe when Today is 0)
  const targetTf = autoPickTab ? pickSmartTimeframe(data.timeframes) : currentTimeframe;
  renderActivity(targetTf);

  // 3. Cross-Game Mode Mastery
  const modesGrid = document.getElementById("modes-grid");
  modesGrid.innerHTML = "";
  (data.modes || []).forEach((m) => {
    const card = document.createElement("div");
    card.className = "mode-card";
    const ratingText = m.rating > 0 ? `${m.rating} Rating` : `${m.wins} Wins`;
    const masteryPct = Math.min(100, Number(m.mastery_pct) || 0);
    card.innerHTML = `
      <div class="mode-top">
        <div>
          <span class="mode-game">${escapeHtml(m.game)}</span>
          <div class="mode-title">${escapeHtml(m.mode_name)}</div>
        </div>
        <span class="rating-tag">${escapeHtml(ratingText)}</span>
      </div>
      <div class="mode-metrics">
        <div><span>Matches</span><strong>${Number(m.total_matches || 0).toLocaleString()}</strong></div>
        <div><span>Win Rate</span><strong>${escapeHtml(m.win_rate)}%</strong></div>
        <div><span>Mastery</span><strong>${escapeHtml(m.mastery_pct)}%</strong></div>
      </div>
      <div class="progress-track">
        <div class="progress-fill" style="width: ${masteryPct}%;"></div>
      </div>
    `;
    modesGrid.appendChild(card);
  });

  // 4. Skill Pentagon + Insights
  renderRadarSVG(data.skills || []);

  const insightsList = document.getElementById("insights-list");
  insightsList.innerHTML = "";
  (data.insights || []).forEach((text) => {
    const item = document.createElement("div");
    item.className = "insight-item";
    item.textContent = text;
    insightsList.appendChild(item);
  });

  const skillBars = document.getElementById("skill-bars-list");
  skillBars.innerHTML = "";
  (data.skills || []).forEach((s) => {
    const row = document.createElement("div");
    row.className = "skill-bar-row";
    const skillScore = Math.min(100, Math.max(0, Number(s.score) || 0));
    row.innerHTML = `
      <div class="skill-bar-meta">
        <span>${escapeHtml(s.skill)}</span>
        <strong>${skillScore}/100</strong>
      </div>
      <div class="progress-track">
        <div class="progress-fill" style="width: ${skillScore}%;"></div>
      </div>
    `;
    skillBars.appendChild(row);
  });

  // 5. Recent Match History
  const feed = document.getElementById("matches-feed");
  feed.innerHTML = "";
  const matches = data.recent_matches || [];
  if (matches.length === 0) {
    feed.innerHTML = `<p class="muted-label">No recent matches available from connected APIs.</p>`;
  } else {
    matches.forEach((m) => {
      const resClass = m.result === "WIN" ? "res-win" : m.result === "LOSS" ? "res-loss" : "res-draw";
      const row = document.createElement("div");
      row.className = "match-row";
      row.innerHTML = `
        <div class="match-left">
          <span class="result-pill ${resClass}">${escapeHtml(m.result)}</span>
          <div class="match-info">
            <div class="match-title">${escapeHtml(m.game)} • ${escapeHtml(m.mode)}</div>
            <div class="match-sub">${escapeHtml(m.detail || "")}</div>
          </div>
        </div>
        <div class="match-right">
          <div class="match-dur">${escapeHtml(m.duration_minutes)}m</div>
          <div class="match-time">${escapeHtml(m.played_at || "")}</div>
        </div>
      `;
      feed.appendChild(row);
    });
  }

  // 6. Global Anonymous Leaderboard
  document.getElementById("lb-total-pill").textContent = `${data.total_players || 0} Players`;
  const tbody = document.getElementById("leaderboard-body");
  tbody.innerHTML = "";
  const currentAliasLower = (data.alias || "").toLowerCase();

  (data.leaderboard || []).forEach((row) => {
    const isYou = (row.alias || "").toLowerCase() === currentAliasLower;
    const tr = document.createElement("tr");
    if (isYou) tr.className = "lb-row-you";
    tr.innerHTML = `
      <td><strong>#${Number(row.rank || 0)}</strong></td>
      <td>
        <span class="lb-alias">${escapeHtml(row.alias)}</span>
        ${isYou ? '<span class="lb-you-tag">YOU</span>' : ""}
      </td>
      <td><span class="lb-tier">${escapeHtml(row.rank_tier)}</span></td>
      <td><span class="lb-games">${escapeHtml((row.games_connected || []).join(", "))}</span></td>
      <td>${escapeHtml(row.win_rate)}%</td>
      <td class="right"><strong>${Math.round(Number(row.mastery_score) || 0).toLocaleString()}</strong></td>
    `;
    tbody.appendChild(tr);
  });
}

async function runSync(inputs) {
  const online = await checkServerHealth();
  if (!online) {
    lastSyncedLabel.textContent = "Server offline — cached view active";
    return;
  }

  isSyncing = true;
  refreshBtn.disabled = true;
  quickDemoBtn.disabled = true;
  refreshBtn.textContent = "Syncing...";
  try {
    const res = await fetch(`${API_BASE}/api/sync`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(inputs),
    });
    const body = await res.json();
    if (!res.ok) throw new Error(body.detail || "Sync failed");
    const now = Date.now();
    await chrome.storage.local.set({
      nexus_inputs: inputs,
      nexus_data: body,
      nexus_synced_at: now,
    });
    isServerOnline = true;
    lastSyncedLabel.textContent = `Updated ${new Date(now).toLocaleTimeString()}`;
    renderDashboard(body, true);
  } catch (err) {
    if (err.message && err.message.includes("Failed to fetch")) {
      isServerOnline = false;
    }
    lastSyncedLabel.textContent = err.message || "Backend offline";
  } finally {
    isSyncing = false;
    refreshBtn.textContent = "\u21BB Refresh Sync";
    updateServerUiState();
  }
}

async function initDashboard() {
  document.querySelectorAll(".toggle-btn").forEach((btn) => {
    btn.addEventListener("click", () => renderActivity(btn.dataset.tf));
  });

  window.addEventListener("resize", () => {
    if (currentData) renderActivity(currentTimeframe);
  });

  statusPill.addEventListener("click", checkServerHealth);

  if (typeof chrome !== "undefined" && chrome.storage && chrome.storage.onChanged) {
    chrome.storage.onChanged.addListener((changes, areaName) => {
      if (areaName !== "local") return;
      if (changes.nexus_synced_at && changes.nexus_synced_at.newValue) {
        lastSyncedLabel.textContent = `Synced ${new Date(changes.nexus_synced_at.newValue).toLocaleTimeString()}`;
      }
      if (changes.nexus_data) {
        if (changes.nexus_data.newValue) {
          renderDashboard(changes.nexus_data.newValue, true);
        } else {
          currentData = null;
          dashboardMain.classList.add("hidden");
          emptyState.classList.remove("hidden");
          lastSyncedLabel.textContent = "Ready";
          updateServerUiState();
        }
      }
    });
  }

  const stored = await chrome.storage.local.get(["nexus_inputs", "nexus_data", "nexus_synced_at"]);
  if (stored.nexus_synced_at) {
    lastSyncedLabel.textContent = `Synced ${new Date(stored.nexus_synced_at).toLocaleTimeString()}`;
  }

  if (stored.nexus_data) {
    renderDashboard(stored.nexus_data, true);
  } else {
    emptyState.classList.remove("hidden");
  }

  await checkServerHealth();

  refreshBtn.addEventListener("click", async () => {
    const latest = await chrome.storage.local.get(["nexus_inputs"]);
    const inputs = latest.nexus_inputs || {
      alias: "NightStalker#07",
      chess_username: "viditchess",
      lichess_username: "DrNykterstein",
      dota_account_id: "105248644",
    };
    runSync(inputs);
  });

  quickDemoBtn.addEventListener("click", () => {
    runSync({
      alias: "NightStalker#07",
      chess_username: "viditchess",
      lichess_username: "DrNykterstein",
      dota_account_id: "105248644",
    });
  });
}

initDashboard();
