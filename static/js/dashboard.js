const POLL_INTERVAL_MS = 1000;

const STATUS_TEXT = {
  Healthy: "Vibration looks normal.",
  Warning: "One detector noticed unusual vibration.",
  Fault: "Both detectors agree: check the machine.",
};

const COLORS = { x: "#0a7d55", y: "#ff7a59", z: "#3d7dd8", score: "#0f2e24", threshold: "#c8352b" };

const el = (id) => document.getElementById(id);
const statusClass = (status) => `is-${status.toLowerCase()}`;

let live = true;
let busy = false;
let ready = false;
let vibrationChart = null;
let scoreChart = null;

async function api(path, options = {}) {
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
  return data;
}

function showMessage(text, type = "") {
  const message = el("message");
  message.textContent = text;
  message.className = `message ${type ? `is-${type}` : ""}`;
}

/* ---------- Charts ---------- */

function createCharts() {
  if (typeof Chart === "undefined") return;
  Chart.defaults.font.family = '"DM Sans", system-ui, sans-serif';
  Chart.defaults.color = "#55645d";

  const common = {
    responsive: true,
    maintainAspectRatio: false,
    animation: false,
    interaction: { mode: "index", intersect: false },
    plugins: { legend: { position: "bottom", labels: { usePointStyle: true, boxWidth: 8 } } },
    elements: { point: { radius: 0 }, line: { borderWidth: 2 } },
  };

  vibrationChart = new Chart(el("vibration-chart"), {
    type: "line",
    data: {
      labels: [],
      datasets: ["x", "y", "z"].map((axis) => ({
        label: `${axis}-axis`, data: [], borderColor: COLORS[axis], backgroundColor: COLORS[axis],
      })),
    },
    options: {
      ...common,
      scales: {
        x: { title: { display: true, text: "time (s)" }, ticks: { maxTicksLimit: 6 } },
        y: { title: { display: true, text: "acceleration (g)" } },
      },
    },
  });

  scoreChart = new Chart(el("score-chart"), {
    type: "line",
    data: {
      labels: [],
      datasets: [
        { label: "Anomaly score", data: [], borderColor: COLORS.score, backgroundColor: COLORS.score },
        { label: "Threshold", data: [], borderColor: COLORS.threshold, backgroundColor: COLORS.threshold, borderDash: [6, 6] },
      ],
    },
    options: {
      ...common,
      scales: {
        x: { ticks: { maxTicksLimit: 6 } },
        y: { title: { display: true, text: "score" } },
      },
    },
  });
}

function centred(values) {
  const mean = values.reduce((a, b) => a + b, 0) / values.length;
  return values.map((v) => +(v - mean).toFixed(4));
}

function updateCharts(state) {
  if (!vibrationChart) return;

  const window = state.window;
  vibrationChart.data.labels = window ? window.time_s.map((t) => (t - window.time_s[0]).toFixed(2)) : [];
  ["x", "y", "z"].forEach((axis, i) => {
    vibrationChart.data.datasets[i].data = window ? centred(window[axis]) : [];
  });
  vibrationChart.update();

  const threshold = state.thresholds ? state.thresholds.score : null;
  scoreChart.data.labels = state.history.map((r) => r.time);
  scoreChart.data.datasets[0].data = state.history.map((r) => r.score);
  scoreChart.data.datasets[1].data = state.history.map(() => threshold);
  scoreChart.update();
}

/* ---------- Rendering ---------- */

function renderBanner(state) {
  const banner = el("banner");
  const chip = el("status-chip");
  banner.className = "banner";
  chip.className = "chip";

  if (!state.calibrated) {
    el("banner-title").textContent = "Step 1: calibrate SpinSense";
    el("banner-text").textContent = "Upload a recording of the washing machine running normally.";
    chip.textContent = "Not calibrated";
    return;
  }
  if (!state.recording) {
    el("banner-title").textContent = "Step 2: load a recording to monitor";
    el("banner-text").textContent = "SpinSense is calibrated and ready to check vibration data.";
    chip.textContent = "Ready";
    return;
  }
  if (!state.latest) {
    el("banner-title").textContent = "Waiting for data…";
    el("banner-text").textContent = "Turn on live monitoring to start.";
    chip.textContent = "Paused";
    return;
  }
  const status = state.latest.status;
  banner.classList.add(statusClass(status));
  chip.classList.add(statusClass(status));
  el("banner-title").textContent = `Machine status: ${status}`;
  el("banner-text").textContent = STATUS_TEXT[status];
  chip.textContent = status;
}

function renderCalibration(state) {
  const status = el("calibration-status");
  const calibration = state.calibration;
  status.classList.toggle("is-done", state.calibrated);
  status.textContent = state.calibrated
    ? `Calibrated on ${calibration.recording} (${calibration.trained_at})`
    : "Not calibrated";

  el("calibrated-on").textContent = calibration ? calibration.recording : "–";
  el("calibrated-seconds").textContent = calibration ? `${calibration.seconds} s` : "–";
  el("score-threshold").textContent = state.thresholds ? state.thresholds.score.toFixed(3) : "–";
  el("rms-threshold").textContent = state.thresholds ? `${state.thresholds.rms.toFixed(4)} g` : "–";
}

function renderMetrics(state) {
  const latest = state.latest;
  const thresholds = state.thresholds;
  el("metric-rms").textContent = latest ? `${latest.rms.toFixed(3)} g` : "–";
  el("metric-score").textContent = latest ? latest.score.toFixed(3) : "–";
  el("metric-freq").textContent = latest ? `${latest.dominant_hz.toFixed(0)} Hz` : "–";
  el("metric-alerts").textContent = state.alert_count;

  el("metric-rms-note").textContent = thresholds ? `Threshold ${thresholds.rms.toFixed(3)} g` : "";
  el("metric-score-note").textContent = thresholds ? `Threshold ${thresholds.score.toFixed(3)}` : "";
  el("metric-freq-note").textContent = `Drum speed ≈ ${state.spin_hz} Hz`;
  el("metric-source").textContent = state.recording ? `Recording: ${state.recording}` : "";
}

function cell(row, text) {
  const td = document.createElement("td");
  td.textContent = text;
  row.appendChild(td);
  return td;
}

function renderAlerts(alerts) {
  const body = el("alerts-body");
  body.replaceChildren();
  alerts.forEach((alert) => {
    const row = document.createElement("tr");
    cell(row, alert.time);
    cell(row, alert.data);
    const tag = document.createElement("span");
    tag.className = `tag ${statusClass(alert.status)}`;
    tag.textContent = alert.status;
    cell(row, "").appendChild(tag);
    cell(row, alert.score.toFixed(3));
    cell(row, alert.rms.toFixed(4));
    body.appendChild(row);
  });
  el("alerts-empty").hidden = alerts.length > 0;
}

function renderScorecard(scorecard) {
  const body = el("scorecard-body");
  body.replaceChildren();
  scorecard.forEach((entry) => {
    const row = document.createElement("tr");
    cell(row, entry.data);
    cell(row, entry.seconds);
    cell(row, `${entry.flagged_pct.toFixed(1)}%`);
    body.appendChild(row);
  });
}

function render(state) {
  ready = state.ready;
  renderBanner(state);
  renderCalibration(state);
  renderMetrics(state);
  renderAlerts(state.alerts);
  renderScorecard(state.scorecard);
  updateCharts(state);
  updateLiveIndicator();
}

/* ---------- Live updates ---------- */

function updateLiveIndicator() {
  const running = live && ready;
  el("live-dot").classList.toggle("is-paused", !running);
  el("live-label").textContent = running ? "Live" : live ? "Idle" : "Paused";
}

async function tick() {
  if (!live || !ready || busy) return;
  busy = true;
  try {
    render(await api("/api/step", { method: "POST" }));
  } catch (error) {
    showMessage(error.message, "error");
  } finally {
    busy = false;
  }
}

/* ---------- Controls ---------- */

function bindUploadForm(form) {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = form.querySelector('input[type="file"]');
    const button = form.querySelector("button");
    const file = input.files[0];
    if (!file) {
      showMessage("Choose a CSV file first.", "error");
      return;
    }

    const body = new FormData();
    body.append("file", file);
    button.disabled = true;
    showMessage("Processing…");
    try {
      render(await api(form.dataset.endpoint, { method: "POST", body }));
      showMessage(`${form.dataset.success} ${file.name}.`, "success");
      input.value = "";
    } catch (error) {
      showMessage(error.message, "error");
    } finally {
      button.disabled = false;
    }
  });
}

function bindControls() {
  document.querySelectorAll("form.upload").forEach(bindUploadForm);

  el("live-toggle").addEventListener("change", (event) => {
    live = event.target.checked;
    updateLiveIndicator();
  });

  el("reset").addEventListener("click", async () => {
    render(await api("/api/reset", { method: "POST" }));
    showMessage("History cleared.", "success");
  });
}

/* ---------- Start ---------- */

async function init() {
  createCharts();
  bindControls();
  render(await api("/api/state"));
  setInterval(tick, POLL_INTERVAL_MS);
}

init();
