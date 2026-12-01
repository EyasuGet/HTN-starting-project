import { createMapView } from "./components/mapView.js";
import { createPlayback } from "./components/playback.js";
import { createSandbox } from "./components/sandbox.js";
import { createTraceExplorer } from "./components/traceExplorer.js";

const scenarioSelect = document.getElementById("scenario-select");
const missionButtons = document.querySelectorAll("#mission-group button");
const resetBtn = document.getElementById("reset-scenario-btn");
const runBtn = document.getElementById("run-btn");
const missionPill = document.getElementById("mission-pill");
const errorBanner = document.getElementById("error-banner");

const mapView = createMapView();
const playback = createPlayback((state, stepIdx, actionName) => {
  mapView.renderState(state, stepIdx, actionName);
});
const traceExplorer = createTraceExplorer();

let scenarios = [];
let activeMission = "retrieve_supplies";
let latestRequestId = 0;

const sandbox = createSandbox(() => {
  runPlanner();
});

function updateScenarioBadge(scenario) {
  if (!scenario) return;
  if (activeMission !== "retrieve_supplies") {
    sandbox.setMeta(`Scenario: ${scenario.name}`);
    return;
  }
  sandbox.setMeta(
    `Expected: ${scenario.expected_solvable ? "Solvable" : "Impossible"}`,
    scenario.expected_solvable ? "solved" : "failed",
  );
}

async function runPlanner() {
  playback.stop();
  errorBanner.style.display = "none";
  const state = sandbox.readState();
  mapView.renderState(state, 0, "start");

  const payload = {
    mission: activeMission,
    state,
    ...sandbox.readSafeguards(),
  };
  missionPill.textContent = activeMission;
  const reqId = ++latestRequestId;

  try {
    const resp = await fetch("/api/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (reqId !== latestRequestId) return;
    if (!resp.ok) {
      throw new Error(data.error || `HTTP ${resp.status}`);
    }

    traceExplorer.setResponse(data);
    if (data.htn.status === "solved") {
      playback.setSteps(data.htn.steps);
    } else if (data.greedy.status === "solved") {
      playback.setSteps(data.greedy.steps);
    } else {
      playback.setSteps([{ step: 0, action: "start", state: data.start_state }]);
    }
  } catch (err) {
    if (reqId !== latestRequestId) return;
    errorBanner.textContent = String(err.message || err);
    errorBanner.style.display = "block";
  }
}

function selectScenarioById(id) {
  const sc = scenarios.find((s) => s.id === id);
  if (!sc) return;
  sandbox.writeState(sc.state);
  updateScenarioBadge(sc);
  runPlanner();
}

async function init() {
  const resp = await fetch("/api/scenarios");
  const data = await resp.json();
  scenarios = data.scenarios;

  scenarioSelect.replaceChildren();
  for (const sc of scenarios) {
    const opt = document.createElement("option");
    opt.value = sc.id;
    opt.textContent = `${sc.name} (${sc.expected_solvable ? "solvable" : "impossible"})`;
    scenarioSelect.appendChild(opt);
  }

  const defaultSc = scenarios.find((s) => s.id === "02_bridge_repair.json") || scenarios[0];
  if (defaultSc) {
    scenarioSelect.value = defaultSc.id;
    selectScenarioById(defaultSc.id);
  }
}

scenarioSelect.addEventListener("change", () => selectScenarioById(scenarioSelect.value));
resetBtn.addEventListener("click", () => selectScenarioById(scenarioSelect.value));
runBtn.addEventListener("click", runPlanner);

missionButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    missionButtons.forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    activeMission = btn.dataset.mission;
    const sc = scenarios.find((s) => s.id === scenarioSelect.value);
    if (sc) updateScenarioBadge(sc);
    runPlanner();
  });
});

init();
