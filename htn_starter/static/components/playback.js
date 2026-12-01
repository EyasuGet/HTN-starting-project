/**
 * Controls step-by-step plan playback, slider scrubbing, and clickable action chips.
 */
export function createPlayback(onStepChange, doc = document) {
  const stepFirst = doc.getElementById("step-first-btn");
  const stepPrev = doc.getElementById("step-prev-btn");
  const playBtn = doc.getElementById("play-btn");
  const stepNext = doc.getElementById("step-next-btn");
  const stepLast = doc.getElementById("step-last-btn");
  const slider = doc.getElementById("step-slider");
  const counter = doc.getElementById("step-counter");
  const chipsContainer = doc.getElementById("action-chips");

  let steps = [];
  let currentIdx = 0;
  let timer = null;

  function stop() {
    if (timer !== null) {
      clearInterval(timer);
      timer = null;
    }
    playBtn.textContent = "Play";
    playBtn.classList.remove("btn-active");
  }

  function render() {
    const maxIdx = Math.max(0, steps.length - 1);
    if (currentIdx > maxIdx) currentIdx = maxIdx;
    slider.max = String(maxIdx);
    slider.value = String(currentIdx);
    counter.textContent = `Step ${currentIdx} / ${maxIdx}`;

    const hasSteps = steps.length > 1;
    stepFirst.disabled = !hasSteps || currentIdx === 0;
    stepPrev.disabled = !hasSteps || currentIdx === 0;
    playBtn.disabled = !hasSteps;
    stepNext.disabled = !hasSteps || currentIdx >= maxIdx;
    stepLast.disabled = !hasSteps || currentIdx >= maxIdx;

    const active = steps[currentIdx];
    if (active) {
      onStepChange(active.state, currentIdx, active.action);
    }

    chipsContainer.replaceChildren();
    steps.forEach((step, idx) => {
      const chip = doc.createElement("button");
      chip.type = "button";
      chip.className = "step-pill";
      if (idx === currentIdx) chip.classList.add("current");
      else if (idx < currentIdx) chip.classList.add("visited");
      chip.textContent = idx === 0 ? "0: start" : `${idx}: ${step.action}`;
      chip.addEventListener("click", () => {
        stop();
        currentIdx = idx;
        render();
      });
      chipsContainer.appendChild(chip);
    });
  }

  function setSteps(nextSteps) {
    stop();
    steps = nextSteps;
    currentIdx = 0;
    render();
  }

  stepFirst.addEventListener("click", () => { stop(); currentIdx = 0; render(); });
  stepPrev.addEventListener("click", () => { stop(); currentIdx = Math.max(0, currentIdx - 1); render(); });
  stepNext.addEventListener("click", () => { stop(); currentIdx = Math.min(steps.length - 1, currentIdx + 1); render(); });
  stepLast.addEventListener("click", () => { stop(); currentIdx = Math.max(0, steps.length - 1); render(); });
  slider.addEventListener("input", () => {
    stop();
    currentIdx = parseInt(slider.value, 10) || 0;
    render();
  });
  playBtn.addEventListener("click", () => {
    if (timer !== null) {
      stop();
      return;
    }
    if (currentIdx >= steps.length - 1) currentIdx = 0;
    render();
    playBtn.textContent = "Pause";
    playBtn.classList.add("btn-active");
    timer = setInterval(() => {
      if (currentIdx >= steps.length - 1) {
        stop();
        return;
      }
      currentIdx += 1;
      render();
    }, 750);
  });

  return { setSteps, stop };
}
