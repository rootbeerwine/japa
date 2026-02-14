import { DEFAULT_MANTRA, resolveChunkIncrements } from "./lib/counting.js";
import { createState, applyIncrement, undoLast, toSnapshot } from "./lib/stateModel.js";
import { loadRuntimeState, saveRuntimeState, saveSession, loadSessions } from "./lib/storage.js";
import { sessionsToCsv, sessionsToDailyCsv, downloadFile } from "./lib/exports.js";

const els = {
  beads: document.getElementById("beads"),
  rounds: document.getElementById("rounds"),
  timer: document.getElementById("timer"),
  networkStatus: document.getElementById("networkStatus"),
  listenBtn: document.getElementById("listenBtn"),
  tapBtn: document.getElementById("tapBtn"),
  undoBtn: document.getElementById("undoBtn"),
  statusText: document.getElementById("statusText"),
  minConfidence: document.getElementById("minConfidence"),
  noiseGate: document.getElementById("noiseGate"),
  maxPerMinute: document.getElementById("maxPerMinute"),
  cooldownSeconds: document.getElementById("cooldownSeconds"),
  maxPerChunk: document.getElementById("maxPerChunk"),
  multiCount: document.getElementById("multiCount"),
  mantras: document.getElementById("mantras"),
  apiBaseUrl: document.getElementById("apiBaseUrl"),
  evidenceList: document.getElementById("evidenceList"),
  exportJsonBtn: document.getElementById("exportJsonBtn"),
  exportCsvBtn: document.getElementById("exportCsvBtn"),
  exportDailyCsvBtn: document.getElementById("exportDailyCsvBtn"),
  installGuide: document.getElementById("installGuide"),
};

const settings = {
  minConfidence: 0.55,
  noiseGateChars: 16,
  maxPerMinute: 30,
  cooldownSeconds: 2.5,
  maxPerChunk: 1,
  multiCount: false,
  mantras: [DEFAULT_MANTRA],
  apiBaseUrl: "",
};

const state = createState();
let mediaRecorder;
let mediaStream;
let timerInterval;
let autosaveTimer;

function pickMimeType() {
  const candidates = [
    "audio/webm;codecs=opus",
    "audio/webm",
    "audio/mp4",
  ];
  for (const type of candidates) {
    if (window.MediaRecorder?.isTypeSupported?.(type)) {
      return type;
    }
  }
  return "";
}

async function boot() {
  const persisted = await loadRuntimeState().catch(() => null);
  if (persisted) {
    Object.assign(state, createState(persisted));
    if (persisted.settings && typeof persisted.settings === "object") {
      Object.assign(settings, persisted.settings);
    }
  }

  populateSettings();
  wireEvents();
  render();
  detectInstallHint();

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("./sw.js").catch(() => {});
  }

  if (state.listening) {
    state.listening = false;
  }
}

function detectInstallHint() {
  const isIPhone = /iPhone/.test(navigator.userAgent);
  const isSafari = /Safari/.test(navigator.userAgent) && !/CriOS|FxiOS/.test(navigator.userAgent);
  const standalone = window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone;
  if (isIPhone && isSafari && !standalone) {
    els.installGuide.classList.remove("hidden");
  }
}

function populateSettings() {
  els.minConfidence.value = String(settings.minConfidence);
  els.noiseGate.value = String(settings.noiseGateChars);
  els.maxPerMinute.value = String(settings.maxPerMinute);
  els.cooldownSeconds.value = String(settings.cooldownSeconds);
  els.maxPerChunk.value = String(settings.maxPerChunk);
  els.multiCount.checked = settings.multiCount;
  els.mantras.value = settings.mantras.join("\n");
  els.apiBaseUrl.value = settings.apiBaseUrl;
}

function wireEvents() {
  els.listenBtn.addEventListener("click", async () => {
    if (state.listening) {
      await stopListening();
    } else {
      await startListening();
    }
  });

  els.tapBtn.addEventListener("click", () => {
    applyIncrement(state, 1, "tap");
    onIncrement(1);
    addEvidence("Manual tap", 1, 1);
    persistSoon();
    render();
  });

  els.undoBtn.addEventListener("click", () => {
    const undone = undoLast(state);
    if (undone > 0) {
      persistSoon();
      render();
    }
  });

  const settingsInputs = [
    els.minConfidence,
    els.noiseGate,
    els.maxPerMinute,
    els.cooldownSeconds,
    els.maxPerChunk,
    els.multiCount,
    els.mantras,
    els.apiBaseUrl,
  ];

  settingsInputs.forEach((input) => {
    input.addEventListener("change", readSettings);
    input.addEventListener("input", readSettings);
  });

  window.addEventListener("online", render);
  window.addEventListener("offline", render);

  els.exportJsonBtn.addEventListener("click", async () => {
    const sessions = await loadSessions().catch(() => []);
    downloadFile("japa-sessions.json", JSON.stringify(sessions, null, 2), "application/json");
  });

  els.exportCsvBtn.addEventListener("click", async () => {
    const sessions = await loadSessions().catch(() => []);
    downloadFile("japa-sessions.csv", sessionsToCsv(sessions), "text/csv");
  });

  els.exportDailyCsvBtn.addEventListener("click", async () => {
    const sessions = await loadSessions().catch(() => []);
    downloadFile("japa-daily-totals.csv", sessionsToDailyCsv(sessions), "text/csv");
  });
}

function readSettings() {
  settings.minConfidence = Number(els.minConfidence.value);
  settings.noiseGateChars = Number(els.noiseGate.value);
  settings.maxPerMinute = Number(els.maxPerMinute.value);
  settings.cooldownSeconds = Number(els.cooldownSeconds.value);
  settings.maxPerChunk = Number(els.maxPerChunk.value);
  settings.multiCount = Boolean(els.multiCount.checked);
  settings.mantras = els.mantras.value
    .split("\n")
    .map((v) => v.trim())
    .filter(Boolean);
  if (settings.mantras.length === 0) {
    settings.mantras = [DEFAULT_MANTRA];
  }
  settings.apiBaseUrl = String(els.apiBaseUrl.value || "").trim().replace(/\/$/, "");
}

function formatTime(ms) {
  const s = Math.floor(ms / 1000);
  const mm = String(Math.floor(s / 60)).padStart(2, "0");
  const ss = String(s % 60).padStart(2, "0");
  return `${mm}:${ss}`;
}

function addEvidence(transcript, confidence, increments) {
  state.evidenceLog.unshift({
    at: Date.now(),
    transcript: transcript.slice(0, 200),
    confidence,
    increments,
  });
  state.evidenceLog = state.evidenceLog.slice(0, 200);
}

function onIncrement(count) {
  const now = Date.now();
  state.lastIncrementAt = now;
  state.recentIncrementTimes.push(...new Array(count).fill(now));
  state.recentIncrementTimes = state.recentIncrementTimes.filter((t) => now - t <= 60000);

  if (navigator.vibrate) {
    const completedRound = state.beads === 0 && count > 0;
    navigator.vibrate(completedRound ? [120, 80, 160] : 50);
  }
}

async function startListening() {
  if (!navigator.onLine) {
    els.statusText.textContent = "Voice mode needs network. Manual tapping still works offline.";
    render();
    return;
  }

  try {
    mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const mimeType = pickMimeType();
    mediaRecorder = mimeType
      ? new MediaRecorder(mediaStream, { mimeType })
      : new MediaRecorder(mediaStream);
    mediaRecorder.ondataavailable = async (event) => {
      if (!state.listening || !event.data || event.data.size === 0) {
        return;
      }
      await processAudioChunk(event.data);
    };

    mediaRecorder.start(24000);
    state.listening = true;
    state.sessionStartedAt = Date.now();
    state.elapsedMs = 0;
    state.sessionStartTotal = state.totalCount;
    timerInterval = setInterval(() => {
      if (!state.listening) {
        return;
      }
      state.elapsedMs = Date.now() - state.sessionStartedAt;
      render();
      persistSoon();
    }, 1000);
    els.statusText.textContent = "Listening...";
    render();
    persistSoon();
  } catch (error) {
    els.statusText.textContent = `Microphone error: ${error.message}`;
    render();
  }
}

async function stopListening() {
  state.listening = false;
  if (timerInterval) {
    clearInterval(timerInterval);
    timerInterval = null;
  }
  if (mediaRecorder && mediaRecorder.state !== "inactive") {
    mediaRecorder.stop();
  }
  if (mediaStream) {
    mediaStream.getTracks().forEach((t) => t.stop());
  }

  const sessionTotal = Math.max(0, state.totalCount - (state.sessionStartTotal || 0));
  const session = {
    id: `session-${Date.now()}`,
    startedAt: state.sessionStartedAt || Date.now(),
    endedAt: Date.now(),
    totalCount: sessionTotal,
    rounds: Math.floor(sessionTotal / 108),
    beads: sessionTotal % 108,
    evidenceCount: state.evidenceLog.length,
  };
  await saveSession(session).catch(() => {});

  els.statusText.textContent = "Stopped";
  render();
  persistSoon();
}

async function processAudioChunk(blob) {
  if (!navigator.onLine) {
    els.statusText.textContent = "Offline during voice mode. Retry when online.";
    return;
  }

  const formData = new FormData();
  formData.append("audio", blob, `chunk-${Date.now()}.webm`);

  let payload;
  try {
    const base = settings.apiBaseUrl || window.location.origin;
    const response = await fetch(`${base}/api/transcribe`, {
      method: "POST",
      body: formData,
    });

    if (!response.ok) {
      throw new Error(`transcribe failed (${response.status})`);
    }

    payload = await response.json();
  } catch (error) {
    els.statusText.textContent = `Transcribe error: ${error.message}`;
    render();
    return;
  }

  const increments = resolveChunkIncrements({
    transcript: payload.transcript,
    confidence: Number(payload.confidence || 0),
    settings,
    timestamps: {
      now: Date.now(),
      lastIncrementAt: state.lastIncrementAt,
    },
    priorWindowIncrements: state.recentIncrementTimes.filter((t) => Date.now() - t <= 60000).length,
  });

  if (increments > 0) {
    applyIncrement(state, increments, "voice");
    onIncrement(increments);
  }

  addEvidence(payload.transcript || "", Number(payload.confidence || 0), increments);
  els.statusText.textContent = `Heard: ${increments > 0 ? `+${increments}` : "no increment"}`;

  persistSoon();
  render();
}

function renderEvidence() {
  els.evidenceList.innerHTML = "";
  for (const item of state.evidenceLog.slice(0, 30)) {
    const li = document.createElement("li");
    const stamp = new Date(item.at).toLocaleTimeString();
    li.textContent = `${stamp} | conf ${Number(item.confidence).toFixed(2)} | +${item.increments} | ${item.transcript}`;
    els.evidenceList.appendChild(li);
  }
}

function render() {
  els.beads.textContent = String(state.beads).padStart(4, "0");
  els.rounds.textContent = String(state.rounds);
  els.timer.textContent = formatTime(state.elapsedMs);
  els.listenBtn.textContent = state.listening ? "Stop" : "Start Listening";
  els.networkStatus.textContent = navigator.onLine ? "Online" : "Offline";
  renderEvidence();
}

function persistSoon() {
  if (autosaveTimer) {
    clearTimeout(autosaveTimer);
  }
  autosaveTimer = setTimeout(() => {
    saveRuntimeState({
      ...toSnapshot(state),
      settings: { ...settings },
    }).catch(() => {});
  }, 180);
}

boot();
