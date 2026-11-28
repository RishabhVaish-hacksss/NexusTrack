const API_BASE = "http://127.0.0.1:8000";

const aliasInput = document.getElementById("alias-input");
const chessInput = document.getElementById("chess-input");
const lichessInput = document.getElementById("lichess-input");
const dotaInput = document.getElementById("dota-input");

const formSection = document.getElementById("form-section");
const overviewSection = document.getElementById("overview-section");

const syncBtn = document.getElementById("sync-btn");
const syncBtnLabel = document.getElementById("sync-btn-label");
const editAccountsBtn = document.getElementById("edit-accounts-btn");
const cancelEditBtn = document.getElementById("cancel-edit-btn");
const resetBtnForm = document.getElementById("reset-btn-form");
const resetBtnOverview = document.getElementById("reset-btn-overview");

const offlineBanner = document.getElementById("offline-banner");
const errorBanner = document.getElementById("error-banner");
const warningBanner = document.getElementById("warning-banner");
const overviewWarningBanner = document.getElementById("overview-warning-banner");

const statusPill = document.getElementById("server-status");
const statusText = document.getElementById("status-text");
const openDashboardBtn = document.getElementById("open-dashboard-btn");

let hasCachedData = false;
let isServerOnline = false;
let isSyncing = false;

function formatDuration(minutes) {
  if (!minutes || minutes <= 0) return "0m";
  if (minutes < 60) return `${Math.round(minutes)}m`;
  return `${(minutes / 60).toFixed(1)}h`;
}

function showError(msg) {
  errorBanner.textContent = msg;
  errorBanner.classList.remove("hidden");
}

function hideError() {
  errorBanner.classList.add("hidden");
  errorBanner.textContent = "";
}

function showWarnings(warnings) {
  const text = warnings && warnings.length > 0 ? warnings.join(" ") : "";
  if (!text) {
    warningBanner.classList.add("hidden");
    overviewWarningBanner.classList.add("hidden");
    warningBanner.textContent = "";
    overviewWarningBanner.textContent = "";
    return;
  }
  warningBanner.textContent = text;
  overviewWarningBanner.textContent = text;
  warningBanner.classList.remove("hidden");
  overviewWarningBanner.classList.remove("hidden");
}

function showFormView() {
  formSection.classList.remove("hidden");
  overviewSection.classList.add("hidden");
  cancelEditBtn.classList.toggle("hidden", !hasCachedData);
  checkServerHealth();
}

function showOverviewView() {
  formSection.classList.add("hidden");
  overviewSection.classList.remove("hidden");
}

function updateServerUiState() {
  if (isServerOnline) {
    statusPill.className = "status-pill status-online";
    statusText.textContent = "Connected";
    statusPill.title = "Backend online at http://127.0.0.1:8000";
    offlineBanner.classList.add("hidden");
    if (!isSyncing) {
      syncBtn.disabled = false;
      syncBtn.title = "Fetch live stats and update rankings";
    }
  } else {
    if (hasCachedData) {
      statusPill.className = "status-pill status-cached-offline";
      statusText.textContent = "Offline (Cached View)";
      statusPill.title = "Backend server stopped. Showing cached data; start start_server.bat to re-sync.";
    } else {
      statusPill.className = "status-pill status-offline";
      statusText.textContent = "Offline";
      statusPill.title = "Backend server offline. Run start_server.bat on 127.0.0.1:8000.";
    }
    offlineBanner.classList.remove("hidden");
    syncBtn.disabled = true;
    syncBtn.title = "Backend server is offline. Run start_server.bat to enable syncing.";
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

function renderOverview(data) {
  if (!data) return;
  hasCachedData = true;

  const tf = data.timeframes || {};
  const today = tf.today || { minutes_played: 0, matches_played: 0 };
  const weekly = tf.weekly || { minutes_played: 0, matches_played: 0 };
  const monthly = tf.monthly || { minutes_played: 0, matches_played: 0 };

  document.getElementById("compact-alias").textContent = data.alias || "NightStalker#07";
  document.getElementById("tf-today-val").textContent = formatDuration(today.minutes_played);
  document.getElementById("tf-today-sub").textContent = `${today.matches_played} matches`;

  document.getElementById("tf-weekly-val").textContent = formatDuration(weekly.minutes_played);
  document.getElementById("tf-weekly-sub").textContent = `${weekly.matches_played} matches`;

  document.getElementById("tf-monthly-val").textContent = formatDuration(monthly.minutes_played);
  document.getElementById("tf-monthly-sub").textContent = `${monthly.matches_played} matches`;

  document.getElementById("mastery-score-val").textContent = Math.round(data.mastery_score || 0).toLocaleString();
  document.getElementById("global-rank-chip").textContent = `#${data.global_rank || "-"}`;

  const rankTier = (data.rank_info && data.rank_info.current_tier) || "Bronze Rookie";
  const tierEl = document.getElementById("rank-tier-val");
  tierEl.textContent = rankTier;
  if (data.rank_info && data.rank_info.color_hex) {
    tierEl.style.color = data.rank_info.color_hex;
  }

  const topSkill = data.top_skill || { skill: "—", score: 0 };
  document.getElementById("top-skill-score").textContent = topSkill.score ?? 0;
  document.getElementById("top-skill-name").textContent = topSkill.skill || "—";

  showWarnings(data.warnings);
  showOverviewView();
  updateServerUiState();
}

async function handleSync() {
  hideError();
  showWarnings([]);

  const online = await checkServerHealth();
  if (!online) {
    showError("Backend server is offline. Run start_server.bat on 127.0.0.1:8000 first.");
    return;
  }

  const payload = {
    alias: aliasInput.value.trim() || "NightStalker#07",
    chess_username: chessInput.value.trim(),
    lichess_username: lichessInput.value.trim(),
    dota_account_id: dotaInput.value.trim(),
  };

  if (!payload.chess_username && !payload.lichess_username && !payload.dota_account_id) {
    showError("Enter at least one game username or ID to sync.");
    return;
  }

  isSyncing = true;
  syncBtn.disabled = true;
  syncBtnLabel.textContent = "Syncing Live Profiles...";

  try {
    const response = await fetch(`${API_BASE}/api/sync`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    const body = await response.json();
    if (!response.ok) {
      throw new Error(body.detail || `Server returned HTTP ${response.status}`);
    }

    await chrome.storage.local.set({
      nexus_inputs: payload,
      nexus_data: body,
      nexus_synced_at: Date.now(),
    });

    isServerOnline = true;
    renderOverview(body);
  } catch (err) {
    const isNetworkErr = err.message && err.message.includes("Failed to fetch");
    if (isNetworkErr) {
      isServerOnline = false;
      updateServerUiState();
      showError("Backend offline. Run start_server.bat on 127.0.0.1:8000 first.");
    } else {
      showError(err.message || "Unable to sync player data.");
    }
  } finally {
    isSyncing = false;
    syncBtnLabel.textContent = "\u26A1 Sync Mastery";
    updateServerUiState();
  }
}

async function handleResetCache() {
  hideError();
  showWarnings([]);
  hasCachedData = false;
  await chrome.storage.local.remove(["nexus_inputs", "nexus_data", "nexus_synced_at"]);

  aliasInput.value = "NightStalker#07";
  chessInput.value = "viditchess";
  lichessInput.value = "DrNykterstein";
  dotaInput.value = "105248644";

  showFormView();
  updateServerUiState();
}

async function initPopup() {
  try {
    const stored = await chrome.storage.local.get(["nexus_inputs", "nexus_data"]);
    if (stored.nexus_inputs) {
      aliasInput.value = stored.nexus_inputs.alias ?? "NightStalker#07";
      chessInput.value = stored.nexus_inputs.chess_username ?? "";
      lichessInput.value = stored.nexus_inputs.lichess_username ?? "";
      dotaInput.value = stored.nexus_inputs.dota_account_id ?? "";
    }
    if (stored.nexus_data) {
      renderOverview(stored.nexus_data);
    } else {
      showFormView();
    }
  } catch (_) {
    showFormView();
  }

  await checkServerHealth();
}

syncBtn.addEventListener("click", handleSync);
editAccountsBtn.addEventListener("click", showFormView);
cancelEditBtn.addEventListener("click", () => {
  if (hasCachedData) showOverviewView();
});
resetBtnForm.addEventListener("click", handleResetCache);
resetBtnOverview.addEventListener("click", handleResetCache);
statusPill.addEventListener("click", checkServerHealth);

openDashboardBtn.addEventListener("click", () => {
  const url = chrome.runtime.getURL("dashboard.html");
  chrome.tabs.create({ url });
});

initPopup();
