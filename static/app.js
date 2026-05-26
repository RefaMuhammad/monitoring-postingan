// ── State ─────────────────────────────────────────────────────────────────────
let urls        = [];
let logs        = [];
let intervalSec = 600;
let lastCheck   = null;   // Date object
let countdown   = null;   // setInterval handle
let checking    = false;

// ── Init ──────────────────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", async () => {
  await fetchConfig();
  await fetchUrls();
  await fetchLogs();
  startClock();
  startCountdown();

  // Event listeners
  document.getElementById("btn-add").addEventListener("click", handleAddUrl);
  document.getElementById("url-input").addEventListener("keydown", e => {
    if (e.key === "Enter") handleAddUrl();
  });
  document.getElementById("btn-check").addEventListener("click", handleCheckNow);
  document.getElementById("btn-save-interval").addEventListener("click", handleSaveInterval);
  document.getElementById("btn-download").addEventListener("click", handleDownload);
});

// ── Clock (WIB dari server) ───────────────────────────────────────────────────
function startClock() {
  const el = document.getElementById("clock");
  async function tick() {
    try {
      const r = await fetch("/api/time");
      const d = await r.json();
      el.textContent = d.datetime + " WIB";
    } catch { el.textContent = "—"; }
  }
  tick();
  setInterval(tick, 5000);
}

// ── Fetch helpers ─────────────────────────────────────────────────────────────
async function fetchConfig() {
  const r = await fetch("/api/config");
  const d = await r.json();
  intervalSec = d.interval;
  document.getElementById("interval-input").value = Math.round(intervalSec / 60);
}

async function fetchUrls() {
  const r = await fetch("/api/urls");
  urls = await r.json();
  renderUrls();
  renderMetrics();
}

async function fetchLogs() {
  const r = await fetch("/api/logs?limit=200");
  const d = await r.json();
  logs = d.logs;
  renderLogs();
}

// ── Countdown ─────────────────────────────────────────────────────────────────
function startCountdown() {
  lastCheck = new Date();
  if (countdown) clearInterval(countdown);
  countdown = setInterval(() => {
    const now     = new Date();
    const elapsed = (now - lastCheck) / 1000;
    const remain  = Math.max(0, intervalSec - elapsed);
    const mins    = String(Math.floor(remain / 60)).padStart(2, "0");
    const secs    = String(Math.floor(remain % 60)).padStart(2, "0");
    document.getElementById("next-check").textContent = `${mins}:${secs}`;
    document.getElementById("progress").style.width = `${(elapsed / intervalSec) * 100}%`;

    // Auto refresh data sesuai interval
    if (remain <= 0) {
      lastCheck = new Date();
      fetchUrls();
      fetchLogs();
    }
  }, 1000);
}

// ── Render ────────────────────────────────────────────────────────────────────
function renderUrls() {
  const list = document.getElementById("url-list");
  if (urls.length === 0) {
    list.innerHTML = '<div class="url-empty">Belum ada URL. Tambahkan di atas.</div>';
    return;
  }
  list.innerHTML = urls.map(u => {
    const st      = u.status;
    const dotCls  = st === "UP" ? "dot-up" : st === "DOWN" ? "dot-down" : st === "UNKNOWN" ? "dot-unknown" : "dot-pending";
    const stCls   = st === "UP" ? "status-up" : st === "DOWN" ? "status-down" : st === "UNKNOWN" ? "status-unknown" : "status-pending";
    const stLabel = st === "UP" ? "● UP" : st === "DOWN" ? "✕ DOWN" : st === "UNKNOWN" ? "⚠ UNKNOWN" : "PENDING";
    const detail  = st === "UP"
      ? `${u.response_ms}ms · HTTP 200`
      : (u.error || (u.response_ms ? `${u.response_ms}ms` : "—"));
    const lastChk = u.last_check ? u.last_check + " WIB" : "—";

    return `
    <div class="url-card">
      <div class="status-dot ${dotCls}"></div>
      <div class="url-text" title="${u.url}">${u.url}</div>
      <div class="url-status ${stCls}">${stLabel}</div>
      <div class="url-detail" title="${detail} · ${lastChk}">${detail}</div>
      <button class="btn-delete" onclick="handleDelete('${u.id}')" title="Hapus">✕</button>
    </div>`;
  }).join("");
}

function renderMetrics() {
  const total   = urls.length;
  const up      = urls.filter(u => u.status === "UP").length;
  const down    = urls.filter(u => u.status === "DOWN").length;
  const msList  = urls.filter(u => u.response_ms).map(u => u.response_ms);
  const avg     = msList.length ? Math.round(msList.reduce((a,b)=>a+b,0)/msList.length) : null;

  document.getElementById("m-total").textContent = total;
  document.getElementById("m-up").textContent    = up;
  document.getElementById("m-down").textContent  = down;
  document.getElementById("m-avg").textContent   = avg ? `${avg}ms` : "—";
}

function renderLogs() {
  const box = document.getElementById("log-box");
  document.getElementById("log-count").textContent = logs.length ? `(${logs.length})` : "";
  if (logs.length === 0) {
    box.innerHTML = '<div class="log-empty">Belum ada log.</div>';
    return;
  }
  box.innerHTML = logs.map(line => {
    // Format: "2026-05-24 14:00:00 WIB : https://... : UP"
    const parts = line.split(" : ");
    if (parts.length < 3) return `<div class="log-line"><span class="log-dt">${line}</span></div>`;
    const dt  = parts[0];
    const url = parts[1];
    const st  = parts[2];
    const stCls = st === "UP" ? "log-st-up" : st === "DOWN" ? "log-st-down" : "log-st-unknown";
    return `
    <div class="log-line">
      <span class="log-dt">${dt}</span>
      <span class="log-sep">:</span>
      <span class="log-url" title="${url}">${url}</span>
      <span class="log-sep">:</span>
      <span class="${stCls}">${st}</span>
    </div>`;
  }).join("");
}

// ── Handlers ──────────────────────────────────────────────────────────────────
async function handleAddUrl() {
  const input = document.getElementById("url-input");
  const url   = input.value.trim();
  if (!url) return;

  const r = await fetch("/api/urls", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });

  if (r.ok) {
    input.value = "";
    toast("URL ditambahkan ✓");
    await fetchUrls();
  } else {
    const d = await r.json();
    toast(d.detail || "Gagal menambah URL", true);
  }
}

async function handleDelete(id) {
  if (!confirm("Hapus URL ini?")) return;
  await fetch(`/api/urls/${id}`, { method: "DELETE" });
  toast("URL dihapus");
  await fetchUrls();
}

async function handleCheckNow() {
  if (checking) return;
  checking = true;
  const btn = document.getElementById("btn-check");
  btn.disabled = true;
  btn.textContent = "⏳ Mengecek...";
  toast("Pengecekan dimulai…");

  await fetch("/api/check", { method: "POST" });

  // Poll hasil tiap 3 detik max 60 detik
  let attempts = 0;
  const poll = setInterval(async () => {
    attempts++;
    await fetchUrls();
    await fetchLogs();
    lastCheck = new Date();
    document.getElementById("last-check").textContent = "baru saja";
    if (attempts >= 20) {
      clearInterval(poll);
      checking = false;
      btn.disabled = false;
      btn.textContent = "▶ Cek Sekarang";
      toast("Cek selesai ✓");
    }
  }, 3000);
}

async function handleSaveInterval() {
  const mins = parseInt(document.getElementById("interval-input").value, 10);
  if (!mins || mins < 1) { toast("Minimal 1 menit", true); return; }
  const r = await fetch("/api/config", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ interval: mins * 60 }),
  });
  if (r.ok) {
    intervalSec = mins * 60;
    startCountdown();
    toast(`Interval diset ke ${mins} menit ✓`);
  }
}

function handleDownload() {
  const content = logs.join("\n");
  const blob    = new Blob([content], { type: "text/plain" });
  const a       = document.createElement("a");
  a.href        = URL.createObjectURL(blob);
  a.download    = `uptime_log_${Date.now()}.txt`;
  a.click();
}

// ── Toast ─────────────────────────────────────────────────────────────────────
let toastTimer;
function toast(msg, isError = false) {
  const el = document.getElementById("toast");
  el.textContent   = msg;
  el.style.borderColor = isError ? "var(--down)" : "var(--border2)";
  el.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), 3000);
}
