/**
 * Manages the interactive starting-state sandbox and search safeguard inputs.
 */
export function createSandbox(onSandboxChange, doc = document) {
  const stLocation = doc.getElementById("st-location");
  const stRaft = doc.getElementById("st-raft");
  const stWood = doc.getElementById("st-wood");
  const stRope = doc.getElementById("st-rope");
  const stStoreWood = doc.getElementById("st-store-wood");
  const stStoreRope = doc.getElementById("st-store-rope");
  const stBridge = doc.getElementById("st-bridge");
  const stCollected = doc.getElementById("st-collected");
  const optDepth = doc.getElementById("opt-depth");
  const optExpansions = doc.getElementById("opt-expansions");
  const scenarioMeta = doc.getElementById("scenario-meta");

  let debounceTimer = null;

  function readState() {
    return {
      location: stLocation.value,
      wood: Math.max(0, parseInt(stWood.value || "0", 10) || 0),
      rope: Math.max(0, parseInt(stRope.value || "0", 10) || 0),
      store_wood: Math.max(0, parseInt(stStoreWood.value || "0", 10) || 0),
      store_rope: Math.max(0, parseInt(stStoreRope.value || "0", 10) || 0),
      bridge_usable: stBridge.checked,
      raft_location: stRaft.value === "" ? null : stRaft.value,
      supplies_collected: stCollected.checked,
    };
  }

  function writeState(state) {
    stLocation.value = state.location;
    stRaft.value = state.raft_location === null ? "" : state.raft_location;
    stWood.value = state.wood;
    stRope.value = state.rope;
    stStoreWood.value = state.store_wood;
    stStoreRope.value = state.store_rope;
    stBridge.checked = Boolean(state.bridge_usable);
    stCollected.checked = Boolean(state.supplies_collected);
  }

  function readSafeguards() {
    return {
      max_depth: parseInt(optDepth.value || "50", 10),
      max_expansions: parseInt(optExpansions.value || "1000", 10),
    };
  }

  function setMeta(text, statusClass = "") {
    scenarioMeta.textContent = text;
    scenarioMeta.className = statusClass ? `pill ${statusClass}` : "pill";
  }

  function notifyChange() {
    setMeta("Custom Sandbox");
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(onSandboxChange, 120);
  }

  for (const el of [
    stLocation, stRaft, stWood, stRope,
    stStoreWood, stStoreRope, stBridge, stCollected,
    optDepth, optExpansions,
  ]) {
    el.addEventListener("change", notifyChange);
  }

  doc.querySelectorAll("[data-inc], [data-dec]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.dataset.inc || btn.dataset.dec;
      const input = doc.getElementById(targetId);
      const cur = parseInt(input.value || "0", 10) || 0;
      input.value = String(btn.dataset.inc ? cur + 1 : Math.max(0, cur - 1));
      notifyChange();
    });
  });

  return { readState, writeState, readSafeguards, setMeta };
}
