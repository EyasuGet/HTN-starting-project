const FILTER_LABELS = {
  all: "",
  decisions: "methods & backtracks · ",
  failures: "failures · ",
};

/**
 * Renders HTN vs. Greedy verdict cards and filterable, depth-guided trace logs.
 */
export function createTraceExplorer(doc = document) {
  const htnVerdictCard = doc.getElementById("htn-verdict-card");
  const greedyVerdictCard = doc.getElementById("greedy-verdict-card");
  const htnBadge = doc.getElementById("htn-badge");
  const greedyBadge = doc.getElementById("greedy-badge");
  const htnNote = doc.getElementById("htn-summary-note");
  const greedyNote = doc.getElementById("greedy-summary-note");

  const tracesGrid = doc.getElementById("traces-grid");
  const htnTracePane = doc.getElementById("htn-trace-pane");
  const greedyTracePane = doc.getElementById("greedy-trace-pane");
  const htnTraceList = doc.getElementById("htn-trace-list");
  const greedyTraceList = doc.getElementById("greedy-trace-list");
  const htnTraceCount = doc.getElementById("htn-trace-count");
  const greedyTraceCount = doc.getElementById("greedy-trace-count");

  let lastResponse = null;
  let traceView = "compare";
  let traceFilter = "all";

  function applyVerdict(cardEl, badgeEl, noteEl, res) {
    cardEl.className = `verdict-card verdict-${res.status}`;
    badgeEl.className = `pill ${res.status}`;
    const backtracks = res.trace.filter((e) => e.event === "backtrack").length;

    if (res.status === "solved") {
      const count = res.plan.length;
      const btNote = backtracks > 0 ? ` · ${backtracks} backtrack${backtracks === 1 ? "" : "s"}` : "";
      badgeEl.textContent = `Solved · ${count} step${count === 1 ? "" : "s"}${btNote}`;
      noteEl.textContent = count === 0
        ? "[] (goal already satisfied)"
        : res.plan.join(" -> ");
    } else if (res.status === "failed") {
      badgeEl.textContent = "Failed (None)";
      const lastFail = [...res.trace].reverse().find((e) => e.event === "condition_failed");
      noteEl.textContent = lastFail ? lastFail.detail : "No applicable method sequence found.";
    } else if (res.status === "limit_exceeded") {
      badgeEl.textContent = "Limit Exceeded";
      noteEl.textContent = `SearchLimitError: ${res.error}`;
    } else {
      badgeEl.textContent = "Invalid";
      noteEl.textContent = res.error || "Validation error";
    }
  }

  function filterEntries(entries) {
    if (traceFilter === "decisions") {
      return entries.filter((e) => ["expand", "method", "backtrack", "plan"].includes(e.event));
    }
    if (traceFilter === "failures") {
      return entries.filter((e) => ["condition_failed", "backtrack", "plan"].includes(e.event));
    }
    return entries;
  }

  function renderPane(listEl, countEl, entries) {
    const filtered = filterEntries(entries);
    const prefix = FILTER_LABELS[traceFilter] || "";
    countEl.textContent = `${prefix}${filtered.length} / ${entries.length} events`;
    listEl.replaceChildren();

    if (filtered.length === 0) {
      const empty = doc.createElement("div");
      empty.className = "log-row";
      empty.style.color = "var(--ink-muted)";
      empty.textContent = "(no matching trace events)";
      listEl.appendChild(empty);
      return;
    }

    for (const entry of filtered) {
      const row = doc.createElement("div");
      row.className = `log-row ev-${entry.event}`;

      if (entry.depth > 0) {
        const guides = doc.createElement("span");
        guides.className = "depth-guides";
        for (let d = 0; d < entry.depth; d += 1) {
          const bar = doc.createElement("span");
          bar.className = "depth-bar";
          guides.appendChild(bar);
        }
        row.appendChild(guides);
      }

      const tag = doc.createElement("span");
      tag.className = `tag ${entry.event}`;
      tag.textContent = entry.event;

      const detail = doc.createElement("span");
      detail.textContent = entry.detail;

      row.appendChild(tag);
      row.appendChild(detail);
      listEl.appendChild(row);
    }
  }

  function renderTraces() {
    if (!lastResponse) return;
    htnTracePane.style.display = traceView === "greedy" ? "none" : "flex";
    greedyTracePane.style.display = traceView === "htn" ? "none" : "flex";
    tracesGrid.classList.toggle("single", traceView !== "compare");
    renderPane(htnTraceList, htnTraceCount, lastResponse.htn.trace);
    renderPane(greedyTraceList, greedyTraceCount, lastResponse.greedy.trace);
  }

  function setResponse(data) {
    lastResponse = data;
    applyVerdict(htnVerdictCard, htnBadge, htnNote, data.htn);
    applyVerdict(greedyVerdictCard, greedyBadge, greedyNote, data.greedy);
    renderTraces();
  }

  doc.querySelectorAll("#view-mode-group button").forEach((btn) => {
    btn.addEventListener("click", () => {
      doc.querySelectorAll("#view-mode-group button").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      traceView = btn.dataset.view;
      renderTraces();
    });
  });

  doc.querySelectorAll("#filter-group button").forEach((btn) => {
    btn.addEventListener("click", () => {
      doc.querySelectorAll("#filter-group button").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      traceFilter = btn.dataset.filter;
      renderTraces();
    });
  });

  return { setResponse };
}
