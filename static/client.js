// client.js - SSE Event Bridge, Hardware Telemetry & Game State Sync.

const el = (id) => document.getElementById(id);
const feedList = el("event-feed");
const boardStage = document.querySelector(".board-stage");

function pushFeed(text) {
  const li = document.createElement("li");
  const t = new Date().toLocaleTimeString("id-ID", { hour12: false });
  li.textContent = `[${t}] ${text}`;
  feedList.prepend(li);
  while (feedList.children.length > 15) {
    feedList.removeChild(feedList.lastChild);
  }
}

function setPill(id, text, cls) {
  const node = el(id);
  node.textContent = text;
  node.className = "pill" + (cls ? " " + cls : "");
}

function updateOverlay(state) {
  el("g-score").textContent = state.score;
  el("g-lines").textContent = state.lines;
  el("g-level").textContent = state.level;

  const statusCls =
    state.status === "PLAYING" ? "ok" : state.status === "GAMEOVER" ? "err" : "warn";
  setPill("g-state", state.status, statusCls);

  el("danger-banner").hidden = !state.danger;
  boardStage.classList.toggle("danger", state.danger);

  const ov = el("game-overlay");
  if (state.status === "PLAYING") {
    ov.hidden = true;
  } else {
    ov.hidden = false;
    el("overlay-title").textContent = state.status;
    if (state.status === "PAUSED") {
      el("overlay-desc").textContent =
        "Permainan dijeda. Tekan RESUME atau Button 2 untuk lanjut (tahan 1.5s untuk restart).";
      el("btn-overlay-start").textContent = "RESUME";
    } else if (state.status === "GAMEOVER") {
      el("overlay-desc").textContent =
        `Skor akhir: ${state.score} (${state.lines} baris). Tekan Button 2 atau klik untuk main lagi.`;
      el("btn-overlay-start").textContent = "PLAY AGAIN";
    } else {
      el("overlay-desc").textContent = "Tekan START, Button 2 (GPIO27), atau tombol Space.";
      el("btn-overlay-start").textContent = "START GAME";
    }
  }
}

async function postGameState(state) {
  try {
    await fetch("/api/game_state", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(state),
    });
  } catch (err) {
    // Abaikan error jaringan sesaat agar gameplay tetap 60 FPS
  }
}

// Inisialisasi engine Tetris
const game = new window.TetrisGame(el("tetris-board"), el("next-piece"), (state) => {
  updateOverlay(state);
  if (state.event !== "SYNC") {
    pushFeed(`GAME -> ${state.event} (score=${state.score})`);
  }
  postGameState(state);
});

// Tombol UI web
el("btn-overlay-start").addEventListener("click", () => game.togglePause());
el("btn-pause").addEventListener("click", () => game.togglePause());
el("btn-restart").addEventListener("click", () => game.handleAction("RESTART"));
el("btn-drop").addEventListener("click", () => game.handleAction("HARD_DROP"));

// Fallback keyboard (untuk uji di laptop atau backup kontrol)
window.addEventListener("keydown", (e) => {
  const map = {
    ArrowLeft: "LEFT",
    ArrowRight: "RIGHT",
    ArrowUp: "ROTATE",
    ArrowDown: "SOFT_DROP",
    " ": "HARD_DROP",
    p: "TOGGLE_PAUSE",
    P: "TOGGLE_PAUSE",
    r: "RESTART",
    R: "RESTART",
  };
  const act = map[e.key];
  if (!act) return;
  e.preventDefault();
  if (act === "HARD_DROP" && (game.status === "READY" || game.status === "GAMEOVER")) {
    game.startNew();
  } else {
    game.handleAction(act);
  }
});

// ---------------------------------------------------------------------------
// Server-Sent Events (/api/events) -> latensi < 20ms dari kamera & tombol fisik
// ---------------------------------------------------------------------------
function connectSSE() {
  const sse = new EventSource("/api/events");

  sse.addEventListener("connected", () => {
    el("sse-dot").className = "status-dot online";
    el("sse-status").textContent = "SSE LIVE";
    el("sse-status").className = "badge online";
    pushFeed("Terhubung ke Raspberry Pi SSE stream");
  });

  sse.onmessage = (evt) => {
    try {
      const msg = JSON.parse(evt.data);
      if (msg.action) {
        game.handleAction(msg.action);
        pushFeed(`${msg.source.toUpperCase()} -> ${msg.action}`);
      }
    } catch (err) {
      /* abaikan payload non-JSON */
    }
  };

  sse.onerror = () => {
    el("sse-dot").className = "status-dot offline";
    el("sse-status").textContent = "RECONNECTING...";
    el("sse-status").className = "badge offline";
  };
}

// ---------------------------------------------------------------------------
// Polling Telemetri 1 Hz (/api/telemetry)
// ---------------------------------------------------------------------------
async function pollTelemetry() {
  try {
    const res = await fetch("/api/telemetry", { cache: "no-store" });
    if (!res.ok) return;
    const d = await res.json();
    const v = d.vision || {};
    const h = d.hardware || {};

    setPill("v-hand", v.hand_detected ? "HAND OK" : "NO HAND", v.hand_detected ? "ok" : "");
    el("v-gesture").textContent = v.raw_gesture || "NONE";
    el("v-pattern").textContent =
      `pattern: ${v.pattern || "0000"} | conf: ${(v.confidence || 0).toFixed(2)}`;

    el("t-fps").textContent = (v.fps || 0).toFixed(1);
    el("t-lat").textContent = `${(v.latency_ms || 0).toFixed(1)} ms`;
    el("t-temp").textContent = v.cpu_temp_c != null ? `${v.cpu_temp_c} °C` : "-- °C";
    el("t-cmd").textContent = (d.game && d.game.last_input) || "-";

    setPill("io-oled", h.oled ? "ACTIVE" : "OFF", h.oled ? "ok" : "");
    setPill("io-btn1", h.btn_drop_pressed ? "PRESSED" : "IDLE", h.btn_drop_pressed ? "warn" : "");
    setPill("io-btn2", h.btn_ctrl_pressed ? "PRESSED" : "IDLE", h.btn_ctrl_pressed ? "warn" : "");
    setPill("io-buz", h.buzzer_enabled ? "ACTIVE" : "OFF", h.buzzer_enabled ? "ok" : "");
  } catch (err) {
    /* coba siklus berikutnya */
  }
}

connectSSE();
pollTelemetry();
setInterval(pollTelemetry, 1000);
