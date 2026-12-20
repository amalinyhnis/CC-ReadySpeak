// ReadyTalk Module 4: loads progress and reports from the API and fills in progress.html (served at /progress).
// /progress?session_id=5 opens the report of session 5, for example when Module 2 has finished.

const NS = "http://www.w3.org/2000/svg";

function levelOf(score) {
  if (score === null || score === undefined) return "none";
  return score >= 75 ? "good" : score >= 50 ? "fair" : "weak";
}

// Smooth path through the points. The curve never goes above or below the real scores
// on either side of it (monotone cubic), so it does not suggest values that did not happen.
function smoothPath(pts) {
  const n = pts.length;
  let d = `M${pts[0][0]} ${pts[0][1]}`;
  if (n < 2) return d;
  const slope = pts.slice(1).map((p, i) => (p[1] - pts[i][1]) / (p[0] - pts[i][0]));
  const tangent = pts.map((_, i) => {
    if (i === 0) return slope[0];
    if (i === n - 1) return slope[n - 2];
    const a = slope[i - 1], b = slope[i];
    return a * b <= 0 ? 0 : 2 * a * b / (a + b);
  });
  for (let i = 0; i < n - 1; i++) {
    const [x0, y0] = pts[i], [x1, y1] = pts[i + 1], h = (x1 - x0) / 3;
    d += `C${x0 + h} ${y0 + tangent[i] * h} ${x1 - h} ${y1 - tangent[i + 1] * h} ${x1} ${y1}`;
  }
  return d;
}

function svgEl(tag, attrs, text) {
  const node = document.createElementNS(NS, tag);
  for (const name in attrs) node.setAttribute(name, attrs[name]);
  if (text !== undefined) node.textContent = text;
  return node;
}

// Colours and line widths are in report.css.
function drawChart(points) {
  const svg = $("chart");
  svg.replaceChildren();
  const W = 640, H = 220, L = 40, R = 16, T = 12, B = 28;
  // Number sessions before removing unscored ones, so "#3" matches the history list.
  const data = points.map((p, i) => ({ readiness: p.readiness, number: i + 1 })).filter(p => p.readiness !== null);
  const x = (i) => data.length === 1 ? (L + W - R) / 2 : L + (W - L - R) * i / (data.length - 1);
  const y = (v) => T + (H - T - B) * (1 - v / 100);
  const line = data.length ? smoothPath(data.map((p, i) => [x(i), y(p.readiness)])) : "";

  // The fill is the same line, closed down to the bottom. It goes first, so the grid shows on top.
  if (data.length) svg.append(svgEl("path", { class: "area", d: `${line}L${x(data.length - 1)} ${y(0)}L${x(0)} ${y(0)}Z` }));
  [0, 25, 50, 75, 100].forEach(v => svg.append(
    svgEl("line", { x1: L, y1: y(v), x2: W - R, y2: y(v) }),
    svgEl("text", { x: L - 12, y: y(v) + 4, "text-anchor": "end" }, v)));
  if (!data.length) {
    svg.append(svgEl("text", { x: W / 2, y: H / 2, "text-anchor": "middle" }, "No scores yet"));
    return;
  }
  svg.append(svgEl("path", { class: "line", d: line }));
  data.forEach((p, i) => svg.append(
    svgEl("circle", { cx: x(i), cy: y(p.readiness), r: 4 }),
    svgEl("text", { x: x(i), y: H - 8, "text-anchor": "middle" }, "#" + p.number)));
}

// Summary cards. `report` is the latest session's report, or null if it could not be loaded.
function drawStats(p, report) {
  $("stats").classList.toggle("hidden", !p.sessions.length);
  if (!p.sessions.length) return;

  const number = p.sessions.length;
  const latest = p.sessions[number - 1].readiness;
  $("statLatest").textContent = latest === null ? "-" : `${latest.toFixed(0)} / 100`;
  $("statLatestNote").textContent = `Session #${number}` + (latest === null ? " has no score" : "");

  // Sessions without a score are skipped, the same as in change_in_readiness.
  const scored = p.sessions.filter(s => s.readiness !== null).map(s => Number(s.readiness.toFixed(1)));
  const change = p.change_in_readiness;
  $("statChange").textContent = change === null ? "-" : `${change > 0 ? "+" : ""}${change}`;
  $("statChangeNote").textContent = change === null
    ? "Practise again to see change"
    : `points, from ${scored[0]} to ${scored[scored.length - 1]}`;

  // The report lists skills weakest first, with unscored skills at the end.
  const weakest = report ? report.skills.find(s => s.score !== null) : undefined;
  $("statWeakest").textContent = weakest ? weakest.label : "-";
  $("statWeakestNote").textContent = weakest
    ? `${weakest.score.toFixed(0)} out of 100 in the latest session`
    : "No skill scores for the latest session";
}

async function loadProgress() {
  setStatus("Loading...");
  try {
    const p = await api(`/api/users/${ReadyTalk.userId()}/progress`);
    const last = p.sessions[p.sessions.length - 1];
    const latestReport = last ? await api(`/api/sessions/${last.session_id}/report`).catch(() => null) : null;
    drawStats(p, latestReport);
    $("progress").classList.remove("hidden");
    drawChart(p.sessions);
    $("progressNote").classList.toggle("hidden", p.sessions.length > 0);
    const tbody = $("rows");
    tbody.replaceChildren();
    p.sessions.forEach((s, i) => {
      const tr = el("tr");
      const score = el("td");
      score.append(el("span", s.readiness === null ? "-" : s.readiness.toFixed(0), "pill " + levelOf(s.readiness)));
      tr.append(el("td", `#${i + 1}  ${fmtDate(s.created_at)}`), score);
      const td = el("td");
      const view = el("button", "View report", "ghost");
      view.onclick = () => showReport(s.session_id);
      const del = el("button", "Delete", "danger");
      armedConfirm(del, "Click again to delete", async () => {
        await api(`/api/sessions/${s.session_id}`, "DELETE");
        $("report").classList.add("hidden");
        await loadProgress();
        setStatus("Session deleted.");
      });
      td.append(view, del);
      tr.append(td);
      tbody.append(tr);
    });
    setStatus("");
  } catch (e) {
    $("progress").classList.add("hidden");
    $("report").classList.add("hidden");
    setStatus(e.message, true);
  }
}

// One sentence that fits the skills in the report.
function headlineFor(skills) {
  const levels = skills.map(s => levelOf(s.score));
  if (levels.includes("weak")) return "Every session gives you something to build on. Start with the first skill to work on.";
  if (levels.includes("fair")) return "You have a solid base. A little polish will take you further.";
  if (levels.includes("good")) return "Great work. Every skill we measured is in good shape.";
  return "No skills were scored this time. Try another recording.";
}

// A card that opens and closes: name and grade on top, details inside.
function skillCard(s) {
  const card = el("details", undefined, "card " + levelOf(s.score));
  card.style.setProperty("--score", s.score ?? 0);  // for the bar in report.css
  const grade = !s.grade ? "not measured" : s.score === null ? s.grade : `${s.grade} · ${s.score.toFixed(0)}`;
  const summary = el("summary");
  summary.append(el("h3", s.label), el("span", grade, "pill " + levelOf(s.score)));
  card.append(summary, el("p", s.measured, "measured"), el("p", s.tip, "tip"));
  if (s.trend) card.append(el("p", s.trend, "trend"));
  if (s.rules.length) {
    const rules = el("ul", undefined, "rules");
    s.rules.forEach(rule => rules.append(el("li", rule)));
    card.append(el("p", "Why this grade:", "small"), rules);
  }
  return card;
}

// The API sends skills weakest first, so each group is weakest first too.
const GROUPS = [
  { title: "What went well", levels: ["good"] },
  { title: "What to work on", levels: ["weak", "fair"] },
  { title: "Not measured", levels: ["none"] },
];

function drawSkills(skills) {
  const weakest = skills.find(s => s.score !== null);
  $("cards").replaceChildren();
  GROUPS.forEach(group => {
    const members = skills.filter(s => group.levels.includes(levelOf(s.score)));
    if (!members.length) return;
    $("cards").append(el("h2", group.title));
    members.forEach(s => {
      const card = skillCard(s);
      card.open = s === weakest;
      $("cards").append(card);
    });
  });
}

async function showReport(sessionId) {
  try {
    const r = await api(`/api/sessions/${sessionId}/report`);
    $("report").classList.remove("hidden");
    $("readiness").textContent = r.readiness === null ? "-" : r.readiness.toFixed(0);
    $("timeNote").textContent = r.time_note || "";
    $("timeNote").classList.toggle("hidden", !r.time_note);
    $("printDate").textContent = fmtDate(r.created_at);
    $("headline").textContent = headlineFor(r.skills);
    $("summary").textContent = r.summary;
    $("source").textContent = r.tips_source === "gemini"
      ? "Tips written by AI (Gemini) from your scores only. Check them before you use them."
      : "Tips from ReadyTalk's built-in advice.";
    $("aiTips").replaceChildren(...r.ai_tips.map(t => el("li", t)));
    drawSkills(r.skills);
    $("report").scrollIntoView({ behavior: "smooth" });
  } catch (e) {
    setStatus(e.message, true);
  }
}

// Printing: open every skill card, then close the ones that were closed before.
let closedCards = [];
window.addEventListener("beforeprint", () => {
  closedCards = [...document.querySelectorAll("#cards details:not([open])")];
  closedCards.forEach(card => { card.open = true; });
});
window.addEventListener("afterprint", () => {
  closedCards.forEach(card => { card.open = false; });
  closedCards = [];
});

$("download").onclick = () => window.print();

// Only for a signed-in user. Anyone else goes to the sign-in page.
ReadyTalk.ready.then(async user => {
  if (!user) { location.replace("/"); return; }
  $("app").classList.remove("hidden");
  await loadProgress();
  const sessionId = new URLSearchParams(location.search).get("session_id");
  if (/^\d+$/.test(sessionId || "")) await showReport(sessionId);
}).catch(e => setStatus(e.message, true));
