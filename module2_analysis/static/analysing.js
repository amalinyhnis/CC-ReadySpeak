/* ReadyTalk Module 2: Analysing progress page.
   Open /analyse?session_id=1&target=3-5%20min
   Set DEMO_MODE = false once /api/sessions/{id}/status is added to main.py. */
(() => {
  const DEMO_MODE = true;
  const CIRC = 2 * Math.PI * 50; // matches r="50" in analysing.html

  const ring = document.getElementById("ring-progress");
  const ringPct = document.getElementById("ring-pct");
  const bar = document.getElementById("progress-bar");
  const sub = document.getElementById("status-sub");
  const stagePill = document.getElementById("stage-pill");
  const targetPill = document.getElementById("target-pill");
  const warnBanner = document.getElementById("warn-banner");

  const params = new URLSearchParams(location.search);
  const sessionId = params.get("session_id") || "demo";
  const target = params.get("target") || "3–5 min";
  targetPill.textContent = `Target: ${target}`;

  function setProgress(pct, message, pillText, pillClass = "none") {
    const val = Math.max(0, Math.min(100, pct));
    ring.style.strokeDashoffset = CIRC - (val / 100) * CIRC;
    ringPct.textContent = `${Math.round(val)}%`;
    bar.setAttribute("aria-valuenow", String(Math.round(val)));
    if (message) sub.textContent = message;
    if (pillText) {
      stagePill.textContent = pillText;
      stagePill.className = `pill ${pillClass}`;
    }
  }

  function setStep(num, state) {
    const item = document.getElementById(`step-${num}`);
    const dot = document.getElementById(`dot-${num}`);
    item.classList.remove("active", "done", "warn");
    if (state === "active") {
      item.classList.add("active");
      dot.textContent = String(num);
    } else if (state === "done") {
      item.classList.add("done");
      dot.textContent = "✓";
    } else if (state === "warn") {
      item.classList.add("warn");
      dot.textContent = "!";
    } else {
      dot.textContent = String(num);
    }
  }

  function showWarnings(warnings = []) {
    if (!warnings.length) return;
    warnBanner.classList.remove("hidden");
    warnBanner.innerHTML = warnings.map(w => `• ${w}`).join("<br>");
  }

  // Matches ReadyTalk's same-origin API when FastAPI adds GET /api/sessions/{id}/status
  async function pollStatus() {
    try {
      const res = await fetch(`/api/sessions/${sessionId}/status`);
      if (!res.ok) throw new Error("Could not read analysis status.");
      const data = await res.json();

      setProgress(
        data.progress ?? 0,
        data.message || "Analysing…",
        data.status === "done" ? "Done" : "Analysing",
        data.status === "done" ? "good" : "none"
      );

      for (let i = 1; i <= 4; i++) {
        if (i < data.step) setStep(i, "done");
        else if (i === data.step) setStep(i, data.status === "done" ? "done" : "active");
        else setStep(i, "");
      }

      if (Array.isArray(data.warnings) && data.warnings.length) {
        showWarnings(data.warnings);
        if (data.warnings.some(w => /audio|whisper|speech/i.test(w))) setStep(2, "warn");
        if (data.warnings.some(w => /visual|face|posture|mediapipe/i.test(w))) setStep(3, "warn");
      }

      if (data.status === "done") {
        setProgress(100, "Analysis complete. Opening your report…", "Complete", "good");
        setTimeout(() => {
          location.href = data.report_url || `/progress?session_id=${encodeURIComponent(sessionId)}`;
        }, 1000);
        return;
      }

      setTimeout(pollStatus, 1000);
    } catch {
      sub.textContent = "Waiting for local backend response…";
      setTimeout(pollStatus, 2000);
    }
  }

  // Standalone animation for screenshots and previewing before backend wiring
  function runDemo() {
    const timeline = [
      { delay: 700,  pct: 25, step: 1, state: "done",   msg: "Audio extracted. Starting Whisper…",          pill: "Step 2 of 4" },
      { delay: 950,  pct: 38, step: 2, state: "active", msg: "Transcribing speech and counting fillers…",   pill: "Listening" },
      { delay: 2000, pct: 55, step: 2, state: "done",   msg: "Speech done. Starting MediaPipe…",            pill: "Step 3 of 4" },
      { delay: 2250, pct: 72, step: 3, state: "active", msg: "Checking eye contact and posture steadiness…", pill: "Watching" },
      { delay: 3400, pct: 88, step: 3, state: "done",   msg: "Visual cues done. Sending metrics to Module 3…", pill: "Step 4 of 4" },
      { delay: 3700, pct: 95, step: 4, state: "active", msg: "Running fuzzy logic scoring…",                pill: "Scoring" },
      { delay: 4500, pct: 100, step: 4, state: "done",  msg: "Analysis complete!",                          pill: "Done", cls: "good" }
    ];

    timeline.forEach(t => {
      setTimeout(() => {
        setProgress(t.pct, t.msg, t.pill, t.cls || "none");
        setStep(t.step, t.state);
      }, t.delay);
    });
  }

  if (DEMO_MODE) runDemo();
  else pollStatus();
})();
