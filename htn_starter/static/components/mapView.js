const CHAR_X = { camp: 116, riverbank: 344, island: 606 };

/**
 * Controls the topographic SVG map and live step state strip.
 */
export function createMapView(doc = document) {
  const charGroup = doc.getElementById("char-group");
  const raftGroup = doc.getElementById("raft-group");
  const bridgeUsable = doc.getElementById("bridge-usable-group");
  const bridgeBroken = doc.getElementById("bridge-broken-group");
  const storeText = doc.getElementById("svg-store-text");
  const invText = doc.getElementById("svg-inv-text");
  const suppliesBox = doc.getElementById("svg-supplies-box");
  const suppliesText = doc.getElementById("svg-supplies-text");
  const stateStrip = doc.getElementById("state-strip");

  function renderState(state, stepIdx = 0, actionName = "start") {
    const charX = CHAR_X[state.location] ?? CHAR_X.camp;
    charGroup.setAttribute("transform", `translate(${charX}, 144)`);
    invText.textContent = `${state.wood}W · ${state.rope}R`;
    storeText.textContent = `${state.store_wood}W · ${state.store_rope}R`;

    bridgeUsable.style.display = state.bridge_usable ? "block" : "none";
    bridgeBroken.style.display = state.bridge_usable ? "none" : "block";

    if (state.raft_location === null) {
      raftGroup.style.display = "none";
    } else {
      raftGroup.style.display = "block";
      const raftX = state.raft_location === "riverbank" ? 412 : 506;
      raftGroup.setAttribute("transform", `translate(${raftX}, 186)`);
    }

    if (state.supplies_collected) {
      suppliesBox.setAttribute("stroke", "#43b581");
      suppliesBox.removeAttribute("stroke-dasharray");
      suppliesText.setAttribute("fill", "#43b581");
      suppliesText.textContent = "COLLECTED";
    } else {
      suppliesBox.setAttribute("stroke", "#e5933a");
      suppliesBox.setAttribute("stroke-dasharray", "4 3");
      suppliesText.setAttribute("fill", "#e5933a");
      suppliesText.textContent = "UNCOLLECTED";
    }

    const leftSpan = doc.createElement("span");
    const strong = doc.createElement("strong");
    strong.textContent = `Step ${stepIdx}: `;
    leftSpan.appendChild(strong);
    leftSpan.appendChild(doc.createTextNode(actionName || "start"));

    const rightSpan = doc.createElement("span");
    rightSpan.textContent =
      `loc=${state.location} · inv=${state.wood}W/${state.rope}R · ` +
      `bridge=${state.bridge_usable ? "usable" : "broken"} · ` +
      `raft=${state.raft_location || "none"}`;

    stateStrip.replaceChildren(leftSpan, rightSpan);
  }

  return { renderState };
}
