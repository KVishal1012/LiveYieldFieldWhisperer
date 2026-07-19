const DEFAULT_REPORT = "My north-east corner looks yellowed after Tuesday's rain.";
const ANOMALY_COORDS = new Set(["0:6", "0:7", "0:8", "1:6", "1:7", "1:8", "2:7"]);
const BASE_CELLS = Array.from({ length: 54 }, (_, index) => {
  const col = index % 9;
  const row = Math.floor(index / 9);
  const isAnomaly = ANOMALY_COORDS.has(`${row}:${col}`);
  const isWatch = !isAnomaly && (col >= 4 || (col === 3 && row <= 2));
  return {
    id: `892a1072${String(index).padStart(3, "0")}`,
    col, row,
    status: isAnomaly ? "anomaly" : isWatch ? "watch" : "healthy",
    ndvi: isAnomaly ? 0.42 + (index % 3) * 0.03 : isWatch ? 0.58 + (index % 4) * 0.02 : 0.71 + (index % 5) * 0.025,
    ndmi: isAnomaly ? 0.62 : isWatch ? 0.46 : 0.34,
    ndviDelta: isAnomaly ? -0.18 : isWatch ? -0.08 : -0.03,
    confidence: isAnomaly ? 0.78 + (index % 4) * 0.04 : 0.62
  };
});

const FIELD_STATE = {
  raw_input: DEFAULT_REPORT,
  symptom_tags: ["yellowing", "post-rain", "north-east"],
  field_id: "F-4421",
  polygon_geom: { type: "Polygon", coordinates: [[[-93.42, 42.01], [-93.38, 42.02], [-93.37, 41.98], [-93.41, 41.97], [-93.42, 42.01]]] },
  h3_cells: BASE_CELLS.map((cell) => cell.id),
  date_range: ["2026-05-24", "2026-05-31"],
  rainfall_mm: 42,
  soil_moisture: 0.42,
  anomaly_cells: BASE_CELLS.filter((cell) => cell.status === "anomaly").map((cell) => cell.id),
  confidence: Object.fromEntries(BASE_CELLS.map((cell) => [cell.id, cell.confidence])),
  diagnosis_text: "Localized waterlogging / poor drainage stress is likely. The north-east cells show a sharp NDVI decline with elevated NDMI after 42 mm of rainfall.",
  deck_payload: { layer: "h3HexagonLayer", resolution: 9, colorBy: "anomaly_confidence", extrusion: false }
};

const icon = (name) => `<span class="ui-icon">${name}</span>`;

document.querySelector("#root").innerHTML = `
  <div class="app-shell">
    <aside class="sidebar">
      <div class="brand"><div class="brand-mark">♮</div><div><strong>Live Yield</strong><span>Field Whisperer</span></div></div>
      <nav>
        ${navItem("Dashboard", "⌂", true)}
        ${navItem("Fields", "◇")}
        ${navItem("Reports", "▤")}
        ${navItem("Settings", "⚙")}
      </nav>
      <div class="sidebar-foot"><div class="avatar">DC</div><div><strong>Daniel Carter</strong><span>Carter Farms</span></div><b>⌄</b></div>
    </aside>
    <main class="workspace">
      <header class="header">
        <div><div class="field-select">North Ridge · Field 27 <b>⌄</b></div><div class="field-meta">${icon("♧")} Corn <span></span> 128.6 ac <span></span> Planted Apr 29, 2026</div></div>
        <div class="header-right"><div class="weather">${icon("☼")}<div><strong>72°F</strong><span>Partly cloudy</span></div></div><div class="today">${icon("□")}<div><strong>May 31, 2026</strong><span>10:24 AM CDT</span></div></div></div>
      </header>
      <div class="workspace-grid">
        <section class="analysis-column">
          <section class="pipeline">
            ${agent("grounding", "⌖", "GeoGrounding", "Field polygon resolved")}
            <div class="pipeline-line"></div>
            ${agent("sentinel", "◉", "Sentinel-2", "B04 · B08 · B11 · SCL")}
            <div class="pipeline-line branch"></div>
            ${agent("weather", "☂", "Weather + Soil", "48h context joined")}
            <div class="pipeline-line"></div>
            ${agent("diagnosis", "⌁", "Diagnosis", "7 anomaly cells scored")}
          </section>
          <section class="map-frame">
            <div class="prompt-bar">${icon("✧")}<input id="report" aria-label="Describe field symptom" value="${DEFAULT_REPORT}"><button id="analyze">${icon("➤")}<span>Analyze</span></button></div>
            <div class="map-canvas">
              <svg class="field-map" viewBox="0 0 720 520" role="img" aria-label="Field anomaly map">
                <defs><linearGradient id="fieldBase" x1="0" x2="1"><stop offset="0%" stop-color="#355e32"/><stop offset="56%" stop-color="#688444"/><stop offset="100%" stop-color="#967b37"/></linearGradient><pattern id="furrows" width="16" height="16" patternUnits="userSpaceOnUse" patternTransform="rotate(12)"><path d="M0 1h16M0 8h16" stroke="#e8dfae" stroke-opacity=".13" stroke-width="2"/></pattern></defs>
                <rect width="720" height="520" fill="#24483b"/><path d="M0 76L720 22M0 480L720 405M32 0L50 520M630 0L590 520" stroke="#b4b37c" stroke-opacity=".16" stroke-width="9"/>
                <path d="M67 72L519 54L664 164L630 434L353 460L100 390L68 205Z" fill="url(#fieldBase)" stroke="#f3edca" stroke-width="6" stroke-linejoin="round"/><path d="M67 72L519 54L664 164L630 434L353 460L100 390L68 205Z" fill="url(#furrows)"/>
                <g id="hexes"></g><path d="M367 88C446 78 522 89 592 145L624 213C591 232 533 244 484 206C454 184 431 152 377 150C348 137 344 110 367 88Z" class="anomaly-outline"/>
              </svg>
              <div class="map-controls"><button>⌖</button><button>+</button><button>−</button><button>▱</button></div>
              <div class="map-caption"><strong>Field 27</strong><span>128.6 ac · H3 resolution 9</span></div>
              <div class="north"><span>N</span><div></div></div>
              <div class="map-legend"><div><b class="legend-dot healthy"></b><span><strong>Healthy</strong><small>NDVI ≥ 0.65</small></span></div><div><b class="legend-dot watch"></b><span><strong>Watch</strong><small>0.45 – 0.65</small></span></div><div><b class="legend-dot anomaly"></b><span><strong>Anomaly</strong><small>NDVI &lt; 0.45</small></span></div></div>
            </div>
          </section>
        </section>
        <aside class="diagnosis-panel">
          <div class="diagnosis-heading"><div><span class="section-label">Diagnosis</span><h2>Waterlogging / Poor Drainage Stress</h2></div><span class="alert-tag">△ Anomaly detected</span></div>
          <p class="diagnosis-copy">${FIELD_STATE.diagnosis_text}</p>
          <div class="confidence"><div><span>Diagnosis confidence</span><strong>82%</strong></div><div class="meter"><i></i></div></div>
          <section class="evidence"><div class="panel-title"><span>Spatial evidence</span><small>NE corner · ${FIELD_STATE.anomaly_cells.length} cells</small></div><div id="metrics"></div></section>
          <section class="cell-inspector"><div class="panel-title"><span>Selected H3 cell</span><small>⬡</small></div><code id="cell-id"></code><div class="cell-grid"><span>Status<strong id="cell-status"></strong></span><span>Cell confidence<strong id="cell-confidence"></strong></span></div></section>
          <section class="actions"><div class="panel-title"><span>Recommended actions</span></div><ol id="recommended-actions"><li>Check field drainage and identify ponding.</li><li>Avoid field traffic until conditions improve.</li><li>Review a targeted nitrogen follow-up once dry.</li></ol></section>
          <button class="payload-toggle" id="payload-toggle">▤ <span>Inspect deck.gl payload</span> ⌄</button><pre id="payload" hidden>${JSON.stringify(FIELD_STATE.deck_payload, null, 2)}</pre>
        </aside>
      </div>
    </main>
  </div>`;

function navItem(label, symbol, active = false) {
  return `<button class="nav-item ${active ? "active" : ""}">${icon(symbol)}<span>${label}</span></button>`;
}

function agent(id, symbol, label, sub) {
  return `<article class="agent-card" data-agent="${id}"><div class="agent-icon">${symbol}</div><div><strong>${label}</strong><span>${sub}</span></div><b class="agent-check">✓</b></article>`;
}

function hexPoints(cx, cy, r) {
  return Array.from({ length: 6 }, (_, index) => {
    const angle = (Math.PI / 3) * index;
    return `${cx + r * Math.cos(angle)},${cy + r * Math.sin(angle)}`;
  }).join(" ");
}

const hexContainer = document.querySelector("#hexes");
BASE_CELLS.forEach((cell) => {
  const polygon = document.createElementNS("http://www.w3.org/2000/svg", "polygon");
  const x = 106 + cell.col * 53 + (cell.row % 2 ? 26 : 0);
  const y = 90 + cell.row * 46;
  polygon.setAttribute("points", hexPoints(x, y, 31));
  polygon.setAttribute("class", `hex ${cell.status}`);
  polygon.dataset.cellId = cell.id;
  polygon.addEventListener("click", () => {
    if (cell.grounded !== false) selectCell(cell, polygon);
  });
  hexContainer.appendChild(polygon);
});

function selectCell(cell, polygon) {
  document.querySelectorAll(".hex").forEach((hex) => hex.classList.remove("selected"));
  polygon?.classList.add("selected");
  document.querySelector("#cell-id").textContent = cell.id;
  document.querySelector("#cell-status").textContent = cell.status;
  document.querySelector("#cell-confidence").textContent = `${Math.round(cell.confidence * 100)}%`;
  const anomaly = cell.status === "anomaly";
  document.querySelector("#metrics").innerHTML = `
    ${metric("♧", "NDVI delta", cell.ndviDelta.toFixed(2), "vs 30d avg", anomaly)}
    ${metric("◒", "NDMI current", cell.ndmi.toFixed(2), anomaly ? "+0.24" : "baseline")}
    ${metric("☂", "Rainfall · 48h", `${FIELD_STATE.rainfall_mm.toFixed(0)} mm`, "telemetry")}
    ${metric("⌁", "Soil moisture", `${FIELD_STATE.soil_moisture.toFixed(2)} m³/m³`, "telemetry")}`;
}

function metric(symbol, label, value, trend, danger = false) {
  return `<div class="metric">${icon(symbol)}<span>${label}</span><strong>${value}</strong><small class="${danger ? "danger" : ""}">${trend}</small></div>`;
}

selectCell(BASE_CELLS[16], document.querySelectorAll(".hex")[16]);
document.querySelector("#payload-toggle").addEventListener("click", () => {
  const payload = document.querySelector("#payload");
  payload.hidden = !payload.hidden;
});
document.querySelectorAll(".nav-item").forEach((item) => item.addEventListener("click", () => {
  document.querySelectorAll(".nav-item").forEach((button) => button.classList.remove("active"));
  item.classList.add("active");
}));
document.querySelector("#analyze").addEventListener("click", runAnalysis);

const AGENT_ICONS = {
  grounding: "⌖",
  sentinel: "◉",
  weather: "☂",
  diagnosis: "⌁"
};

async function runAnalysis() {
  const button = document.querySelector("#analyze");
  if (button.disabled) return;
  button.disabled = true;
  button.querySelector("span").textContent = "Analyzing";
  const grounding = document.querySelector('[data-agent="grounding"]');
  const sentinel = document.querySelector('[data-agent="sentinel"]');
  const weather = document.querySelector('[data-agent="weather"]');
  const diagnosis = document.querySelector('[data-agent="diagnosis"]');
  setRunning(grounding, "Resolving plain language");

  try {
    await delay(180);
    clearRunning(grounding, "Field polygon resolved");
    setRunning(sentinel, "Searching imagery fixture");
    setRunning(weather, "Joining telemetry fixture");

    const response = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        raw_input: document.querySelector("#report").value,
        field_id: FIELD_STATE.field_id
      })
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.message || "Analysis request failed");

    clearRunning(
      sentinel,
      payload.evidence.imagery.cloud_retry_count
        ? "Cloud retry complete · ±7 days"
        : "B04 · B08 · B11 · SCL"
    );
    clearRunning(weather, "Weather + soil joined");
    setRunning(diagnosis, "Scoring grounded cells");
    applyAnalysisResponse(payload);
    clearRunning(diagnosis, `${payload.diagnosis.anomaly_cells.length} anomaly cells scored`);
  } catch (error) {
    [grounding, sentinel, weather, diagnosis].forEach((card) => {
      clearRunning(card, "Analysis unavailable");
    });
    document.querySelector(".diagnosis-heading h2").textContent = "Analysis unavailable";
    document.querySelector(".diagnosis-copy").textContent = error instanceof Error
      ? error.message
      : "The analysis request could not be completed.";
    document.querySelector(".alert-tag").textContent = "△ Request failed";
  } finally {
    button.disabled = false;
    button.querySelector("span").textContent = "Analyze";
  }
}

function delay(milliseconds) {
  return new Promise((resolve) => window.setTimeout(resolve, milliseconds));
}

function applyAnalysisResponse(response) {
  const { field, evidence, diagnosis, deck_payload: deckPayload } = response;
  const imagery = evidence.imagery;
  const telemetry = evidence.telemetry;
  const groundedCells = new Set(field.h3_cells);
  const anomalyCells = new Set(diagnosis.anomaly_cells);

  Object.assign(FIELD_STATE, {
    raw_input: response.input.raw_input,
    symptom_tags: response.input.symptom_tags,
    field_id: field.field_id,
    polygon_geom: field.polygon_geom,
    h3_cells: field.h3_cells,
    date_range: field.date_range,
    rainfall_mm: telemetry.rainfall_mm,
    soil_moisture: telemetry.soil_moisture,
    anomaly_cells: diagnosis.anomaly_cells,
    confidence: diagnosis.confidence,
    diagnosis_text: diagnosis.text,
    deck_payload: deckPayload
  });

  BASE_CELLS.forEach((cell) => {
    const polygon = document.querySelector(`[data-cell-id="${cell.id}"]`);
    cell.grounded = groundedCells.has(cell.id);
    if (cell.grounded) {
      cell.ndvi = imagery.ndvi_grid[cell.id];
      cell.ndmi = imagery.ndmi_grid[cell.id];
      cell.ndviDelta = imagery.ndvi_delta[cell.id];
      cell.confidence = diagnosis.confidence[cell.id];
      cell.status = anomalyCells.has(cell.id)
        ? "anomaly"
        : cell.ndviDelta <= -0.06 ? "watch" : "healthy";
    } else {
      cell.status = "outside";
    }
    polygon.setAttribute("class", `hex ${cell.status}`);
  });

  document.querySelector(".diagnosis-heading h2").textContent = diagnosis.title;
  document.querySelector(".diagnosis-copy").textContent = diagnosis.text;
  document.querySelector(".alert-tag").textContent = diagnosis.anomaly_cells.length
    ? "△ Anomaly detected"
    : "✓ No strong anomaly";
  document.querySelector(".confidence strong").textContent = `${Math.round(diagnosis.overall_confidence * 100)}%`;
  document.querySelector(".confidence .meter i").style.width = `${Math.round(diagnosis.overall_confidence * 100)}%`;
  document.querySelector(".evidence .panel-title small").textContent = `${field.grounded_region} · ${diagnosis.anomaly_cells.length} cells`;
  document.querySelector("#payload").textContent = JSON.stringify(deckPayload, null, 2);

  const actions = document.querySelector("#recommended-actions");
  actions.replaceChildren(...diagnosis.recommended_actions.map((action) => {
    const item = document.createElement("li");
    item.textContent = action;
    return item;
  }));

  const selected = BASE_CELLS.find((cell) => anomalyCells.has(cell.id))
    || BASE_CELLS.find((cell) => cell.grounded);
  if (selected) {
    selectCell(selected, document.querySelector(`[data-cell-id="${selected.id}"]`));
  }
}

function setRunning(agentCard, message) {
  agentCard.classList.add("running");
  agentCard.querySelector(".agent-icon").textContent = "↻";
  agentCard.querySelector(".agent-icon").classList.add("spin");
  agentCard.querySelector("span").textContent = message;
}

function clearRunning(agentCard, message) {
  agentCard.classList.remove("running");
  agentCard.querySelector(".agent-icon").classList.remove("spin");
  agentCard.querySelector(".agent-icon").textContent = AGENT_ICONS[agentCard.dataset.agent];
  agentCard.querySelector("span").textContent = message;
}
