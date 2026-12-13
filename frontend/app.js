/* Football Intelligence — premium frontend logic (vanilla JS, no frameworks) */
"use strict";
const $ = (id) => document.getElementById(id);
const pct = (p, d = 1) => (p * 100).toFixed(d) + "%";
let META = null;

async function api(path, options) {
  const res = await fetch(path, options);
  if (!res.ok) {
    let msg = "HTTP " + res.status;
    try { msg = (await res.json()).detail || msg; } catch (e) { /* keep status */ }
    throw new Error(msg);
  }
  return res.json();
}
const post = (path, body) => api(path, {
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body)
});

function setError(container, err) {
  container.innerHTML = `<div class="error-box">⚠ ${err.message || err}</div>`;
}
function setLoading(btn, text) {
  if (btn) { btn.disabled = true; btn.dataset.orig = btn.textContent; btn.textContent = text; }
}
function clearLoading(btn) {
  if (btn) { btn.disabled = false; if (btn.dataset.orig) btn.textContent = btn.dataset.orig; }
}

/* ---------------- selects ---------------- */
function fillLeagues(selectEl, preferred) {
  const leagues = META.leagues || [];
  selectEl.innerHTML = leagues.map(l => `<option>${l}</option>`).join("");
  const wanted = preferred || "Premier League";
  selectEl.value = leagues.includes(wanted) ? wanted : (leagues[0] || "");
}
async function fillTeams(league, selectEl, keepValue) {
  const data = await api("/api/teams?league=" + encodeURIComponent(league));
  const teams = data.teams || [];
  selectEl.innerHTML = teams.map(t => `<option>${t}</option>`).join("");
  if (keepValue && teams.includes(keepValue)) selectEl.value = keepValue;
  return teams;
}
function wireCascade(leagueEl, teamEls, onChange) {
  leagueEl.addEventListener("change", async () => {
    const league = leagueEl.value;
    let first = null;
    for (const [el, keep] of teamEls) {
      const teams = await fillTeams(league, el, keep ? el.value : null);
      if (el.id === "matchesTeam") {
        el.insertAdjacentHTML("afterbegin", '<option value="">All teams</option>');
        el.value = "";
      }
      if (!first) first = teams[0];
      if (keep && first && el.value === teams[0] && teams.length > 1 && el !== teamEls[0][0]) {
        // away selector defaults to a different team than home
      }
    }
    // ensure home != away where both selects exist
    if (teamEls.length === 2) {
      const [hEl, aEl] = teamEls.map(x => x[0]);
      if (hEl.value === aEl.value) {
        const alt = [...aEl.options].map(o => o.value).find(v => v !== hEl.value);
        if (alt) aEl.value = alt;
      }
    }
    if (onChange) onChange(league);
  });
}

/* ---------------- rendering helpers ---------------- */
function miniPills(s) {
  return [...(s || "")].map(ch =>
    `<span class="fp fp-sm fp-${ch === "W" || ch === "D" || ch === "L" ? ch : "D"}">${ch}</span>`).join("");
}
const STANDINGS_COLS = [
  { key: "team", label: "#" }, { key: "P", label: "P", num: 1 }, { key: "W", label: "W", num: 1 },
  { key: "D", label: "D", num: 1 }, { key: "L", label: "L", num: 1 }, { key: "GF", label: "GF", num: 1 },
  { key: "GA", label: "GA", num: 1 }, { key: "GD", label: "GD", num: 1 }, { key: "Pts", label: "Pts", num: 1 },
  { key: "form5", label: "Form", fmt: (v) => miniPills(v) },
];

function tableHTML(rows, cols) {
  const head = cols.map(c => `<th class="${c.num ? "num" : ""}">${c.label}</th>`).join("");
  const body = rows.map(r => "<tr>" + cols.map(c => {
    const v = r[c.key];
    const txt = c.fmt ? c.fmt(v) : v;
    return `<td class="${c.num ? "num" : ""}">${txt}</td>`;
  }).join("") + "</tr>").join("");
  return `<table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
}

function barRow(label, value, cls, valText) {
  return `<div class="pb-row"><div class="pb-label">${label}</div>
    <div class="pb-track"><div class="pb-fill ${cls}" data-w="${(value * 100).toFixed(1)}"></div></div>
    <div class="pb-val">${valText}</div></div>`;
}
function animateBars(root) {
  root.querySelectorAll(".pb-fill").forEach(el => {
    el.style.width = "0%";
    requestAnimationFrame(() => requestAnimationFrame(() => { el.style.width = el.dataset.w + "%"; }));
  });
}

function lerpColor(a, b, t) {
  return a.map((v, i) => Math.round(v + (b[i] - v) * t));
}
function heatColor(t) {
  const c1 = [49, 48, 163], c2 = [34, 211, 238], dark = [23, 27, 54];
  const c = t < 0.5 ? lerpColor(dark, c1, t * 2) : lerpColor(c1, c2, (t - 0.5) * 2);
  return `rgb(${c[0]},${c[1]},${c[2]})`;
}
function renderHeatmap(container, matrix, home, away) {
  const n = matrix.length;
  const max = Math.max(...matrix.flat(), 1e-9);
  let html = `<div class="heatmap" style="grid-template-columns:24px repeat(${n},1fr)">`;
  html += `<div class="hm-axis"></div>` + Array.from({ length: n }, (_, j) =>
    `<div class="hm-axis">${j}</div>`).join("");
  for (let i = 0; i < n; i++) {
    html += `<div class="hm-axis">${i}</div>`;
    for (let j = 0; j < n; j++) {
      const p = matrix[i][j];
      const t = p / max;
      const bg = heatColor(Math.min(1, 0.06 + t * 0.94));
      const fg = t > 0.45 ? "#fff" : "#C7CEDD";
      html += `<div class="hm-cell" title="${home} ${i}–${j} ${away}: ${pct(p, 2)}" style="background:${bg};color:${fg}">${p >= 0.008 ? pct(p, 1) : ""}</div>`;
    }
  }
  html += "</div>";
  container.innerHTML = html;
}

function drawLineChart(canvas, labels, s1, s2) {
  const dpr = window.devicePixelRatio || 1;
  const W = canvas.clientWidth || 520, H = canvas.clientHeight || 220;
  canvas.width = W * dpr; canvas.height = H * dpr;
  canvas.style.height = H + "px";
  const ctx = canvas.getContext("2d");
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, W, H);
  const pad = { l: 34, r: 12, t: 14, b: 26 };
  const cw = W - pad.l - pad.r, ch = H - pad.t - pad.b;
  const all = [...s1, ...s2];
  const maxV = Math.max(3, ...all);
  ctx.font = "11px Inter, sans-serif";
  for (let g = 0; g <= 3; g++) {
    const y = pad.t + (ch * g) / 3;
    const val = (maxV * (1 - g / 3)).toFixed(0);
    ctx.strokeStyle = "rgba(148,163,184,.12)"; ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(W - pad.r, y); ctx.stroke();
    ctx.fillStyle = "#8B93A7"; ctx.textAlign = "right"; ctx.fillText(val, pad.l - 8, y + 4);
  }
  const plot = (data, color) => {
    if (!data.length) return;
    ctx.strokeStyle = color; ctx.lineWidth = 2.5; ctx.lineJoin = "round"; ctx.beginPath();
    data.forEach((v, i) => {
      const x = pad.l + (cw * (data.length === 1 ? 0.5 : i / (data.length - 1)));
      const y = pad.t + ch - (v / maxV) * ch;
      i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    });
    ctx.stroke();
    const lx = pad.l + cw, ly = pad.t + ch - (data[data.length - 1] / maxV) * ch;
    ctx.fillStyle = color; ctx.beginPath(); ctx.arc(lx, ly, 4, 0, Math.PI * 2); ctx.fill();
  };
  plot(s1, "#22D3EE"); plot(s2, "#FB7185");
  ctx.fillStyle = "#8B93A7"; ctx.textAlign = "left";
  if (labels.length) ctx.fillText(labels[0], pad.l, H - 6);
  ctx.textAlign = "right";
  if (labels.length) ctx.fillText(labels[labels.length - 1], W - pad.r, H - 6);
}

/* ---------------- views ---------------- */
const VIEW_TITLES = {
  dashboard: ["Dashboard", "European football, quantified."],
  predictor: ["Match Predictor", "Ensemble probabilities for your fixture."],
  team: ["Team Analysis", "Form, splits and efficiency."],
  league: ["League Analysis", "Tables and scoring patterns."],
  matches: ["Matches & Results", "Browse every match — click for full detail."],
  scores: ["Correct Score Explorer", "Full scoreline probability grid."],
  goals: ["Goals Probability", "Totals, over/under and BTTS."],
  models: ["Model Performance", "Chronological out-of-sample backtest."],
  data: ["Data & Leagues", "What is in your local database."],
};
function showView(name) {
  document.querySelectorAll(".view").forEach(v => v.classList.remove("active"));
  $("view-" + name).classList.add("active");
  document.querySelectorAll(".nav-item").forEach(b => b.classList.toggle("active", b.dataset.view === name));
  const [t, s] = VIEW_TITLES[name] || [name, ""];
  $("viewTitle").textContent = t; $("viewSub").textContent = s;
  $("sidebar").classList.remove("open");
  window.scrollTo({ top: 0 });
}

async function loadDashboard() {
  const league = $("dashLeague").value;
  const teams = await fillTeams(league, $("dashTeam"), $("dashTeam").value);
  const data = await api("/api/league?league=" + encodeURIComponent(league));
  const rows = data.table.map((r, i) => ({ ...r, team: `${i + 1}. ${r.team}` }));
  $("dashTableWrap").innerHTML = rows.length ? tableHTML(rows, STANDINGS_COLS)
    : '<div class="muted">No matches for this league yet.</div>';
  if ($("dashTeam").value) {
    const team = await api("/api/team", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ league, team: $("dashTeam").value }) }).catch(() => null);
    if (team) drawLineChart($("dashChart"), team.series.dates, team.series.goals_for, team.series.goals_against);
  }
  return teams;
}

async function loadLeagueView() {
  const league = $("leagueViewSelect").value;
  const data = await api("/api/league?league=" + encodeURIComponent(league));
  const s = data.summary || {};
  const cards = [
    ["Matches", s.matches ?? "—"], ["Avg home goals", s.avg_home_goals?.toFixed(2) ?? "—"],
    ["Avg away goals", s.avg_away_goals?.toFixed(2) ?? "—"], ["Avg total", s.avg_total_goals?.toFixed(2) ?? "—"],
    ["Home wins", s.home_win_pct != null ? pct(s.home_win_pct) : "—"],
    ["Draws", s.draw_pct != null ? pct(s.draw_pct) : "—"],
    ["BTTS", s.btts_pct != null ? pct(s.btts_pct) : "—"],
    ["Over 2.5", s.over25_pct != null ? pct(s.over25_pct) : "—"],
  ];
  $("leagueCards").innerHTML = cards.map(([k, v]) =>
    `<div class="card stat" style="margin:0"><div class="stat-label">${k}</div><div class="stat-value">${v}</div></div>`).join("");
  const rows = data.table.map((r, i) => ({ ...r, team: `${i + 1}. ${r.team}` }));
  $("leagueTableWrap").innerHTML = rows.length ? tableHTML(rows, STANDINGS_COLS) : '<div class="muted">No data.</div>';
  $("leagueSeasonNote").textContent = data.season
    ? `Standings: ${data.season} (${data.season_matches ?? rows.length} matches) · summary cards cover all imported seasons.` : "";
  const byGF = [...data.table].sort((a, b) => b.GF - a.GF).slice(0, 5);
  const byGA = [...data.table].sort((a, b) => a.GA - b.GA).slice(0, 5);
  const mini = (title, list, key) =>
    `<div><h3 style="margin-top:18px">${title}</h3>` +
    `<table><tbody>` + list.map(r => `<tr><td>${r.team}</td><td class="num"><b>${r[key]}</b></td></tr>`).join("") +
    `</tbody></table></div>`;
  $("leagueExtremes").innerHTML = data.table.length
    ? `<div class="grid-2">${mini("⚽ Best attack (goals for)", byGF, "GF")}${mini("🧱 Best defence (fewest conceded)", byGA, "GA")}</div>` : "";
}

function renderPredictInto(payload, els) {
  const p = payload.probs;
  els.title.textContent = `${payload.home} vs ${payload.away}`;
  els.bars.innerHTML =
    barRow("🏠 Home", p.home, "pb-home", pct(p.home)) +
    barRow("🤝 Draw", p.draw, "pb-draw", pct(p.draw)) +
    barRow("✈️ Away", p.away, "pb-away", pct(p.away));
  animateBars(els.bars);
  const rel = payload.reliability || {};
  const cls = rel.level === "High data reliability" ? "badge-high" :
    rel.level === "Low data reliability" ? "badge-low" : "badge-moderate";
  els.reliability.innerHTML = `<span class="badge ${cls}">● ${rel.level || "—"} · score ${rel.score ?? "—"}</span>`;
  els.chips.innerHTML =
    `<span class="chip">λ home ${payload.lambda_home.toFixed(2)}</span>` +
    `<span class="chip">λ away ${payload.lambda_away.toFixed(2)}</span>` +
    `<span class="chip">Elo diff ${payload.elo_diff >= 0 ? "+" : ""}${Math.round(payload.elo_diff)}</span>` +
    `<span class="chip">Prior matches H ${payload.n_prior_home} · A ${payload.n_prior_away}</span>`;
  els.factors.innerHTML = `<ul class="factors">${(payload.factors || []).map(f => `<li>${f}</li>`).join("")}</ul>`;
  const o25 = payload.over["2.5"], u25 = payload.under["2.5"];
  els.markets.innerHTML =
    barRow("Over 2.5", o25, "pb-slate", pct(o25)) +
    barRow("Under 2.5", u25, "pb-draw", pct(u25)) +
    barRow("BTTS Yes", payload.btts_yes, "pb-home", pct(payload.btts_yes)) +
    barRow("BTTS No", payload.btts_no, "pb-draw", pct(payload.btts_no));
  animateBars(els.markets);
  els.topScores.innerHTML = (payload.top_scores || []).slice(0, 8).map(([h, a, pr]) =>
    `<div class="score-row"><span>${h} – ${a}</span><b>${pct(pr, 2)}</b></div>`).join("");
  if (els.odds) {
    const oa = payload.odds_analysis;
    if (oa && oa.available) {
      els.odds.innerHTML = `<h3 style="margin-top:18px">Odds value (overround ${pct(oa.overround)})</h3>` +
        `<table><thead><tr><th>Outcome</th><th class="num">Model</th><th class="num">Odds</th><th class="num">EV / unit</th></tr></thead><tbody>` +
        oa.rows.map(r => `<tr><td>${r.outcome}</td><td class="num">${pct(r.model_prob)}</td><td class="num">${r.decimal_odds.toFixed(2)}</td>` +
          `<td class="num ${r.expected_value_per_unit > 0 ? "ev-pos" : "ev-neg"}">${r.expected_value_per_unit >= 0 ? "+" : ""}${r.expected_value_per_unit.toFixed(3)}</td></tr>`).join("") +
        `</tbody></table><div class="muted" style="margin-top:8px">${oa.limitations || ""} Positive EV is a long-run expectation, never guaranteed profit.</div>`;
    } else {
      els.odds.innerHTML = `<div class="muted" style="margin-top:12px">Enter all three decimal odds (1 / X / 2) above and Predict to see value analysis.</div>`;
    }
  }
  els.wrap.classList.remove("hidden");
}

async function runPredict(leagueEl, homeEl, awayEl, btn, render, extra = {}) {
  setLoading(btn, "Predicting…");
  try {
    const payload = await post("/api/predict", { league: leagueEl.value, home: homeEl.value, away: awayEl.value, ...extra });
    render(payload);
    return payload;
  } catch (err) {
    document.querySelectorAll(".error-box").forEach(e => e.remove());
    const div = document.createElement("div");
    setError(div, err);
    btn.closest(".view").prepend(div.firstChild);
    throw err;
  } finally { clearLoading(btn); }
}

async function loadTeam() {
  const league = $("teamLeague").value, team = $("teamSelect").value;
  const btn = $("teamBtn"); setLoading(btn, "Loading…");
  try {
    const t = await post("/api/team", { league, team });
    const f5 = t.form5 || {}, f10 = t.form10 || {};
    $("teamCards").innerHTML = [
      ["Played", t.played], ["Goals scored / game", t.gf_avg?.toFixed(2)],
      ["Goals conceded / game", t.ga_avg?.toFixed(2)],
      ["Elo rating", t.elo ? Math.round(t.elo) : "—"],
      ["xG / game", t.xg_avg != null ? t.xg_avg.toFixed(2) : "n/a"],
      ["Rest days", t.rest_days != null ? Math.round(t.rest_days) : "—"],
    ].map(([k, v]) => `<div class="card stat" style="margin:0"><div class="stat-label">${k}</div><div class="stat-value">${v ?? "—"}</div></div>`).join("");
    const pills = (s) => [...(s || "")].map(ch =>
      `<span class="fp fp-${ch === "W" || ch === "D" || ch === "L" ? ch : "D"}">${ch}</span>`).join("");
    $("teamForm").innerHTML =
      `<div class="muted">Last 5 (${f5.points ?? 0} pts)</div><div class="form-pills">${pills(f5.form) || "—"}</div>` +
      `<div class="muted">Last 10 (${f10.points ?? 0} pts)</div><div class="form-pills">${pills(f10.form) || "—"}</div>`;
    const h = t.home || {}, a = t.away || {};
    $("teamSplits").innerHTML =
      `🏠 Home: P${h.played ?? 0} · ${h.w ?? 0}W ${h.d ?? 0}D ${h.l ?? 0}L · GF ${(h.gf_avg ?? 0).toFixed(2)} · GA ${(h.ga_avg ?? 0).toFixed(2)}<br>` +
      `✈️ Away: P${a.played ?? 0} · ${a.w ?? 0}W ${a.d ?? 0}D ${a.l ?? 0}L · GF ${(a.gf_avg ?? 0).toFixed(2)} · GA ${(a.ga_avg ?? 0).toFixed(2)}`;
    $("teamResults").innerHTML = (t.recent_results && t.recent_results.length)
      ? tableHTML(t.recent_results, [
          { key: "date", label: "Date" }, { key: "opponent", label: "Opponent" },
          { key: "venue", label: "Venue" }, { key: "score", label: "Score", num: true },
          { key: "result", label: "Result", fmt: (v) => `<span class="fp fp-sm fp-${v}">${v}</span>` },
        ])
      : '<div class="muted">No recent matches.</div>';
    $("teamResult").classList.remove("hidden");
    requestAnimationFrame(() => drawLineChart($("teamChart"), t.series.dates, t.series.goals_for, t.series.goals_against));
  } catch (err) {
    $("teamResult").classList.remove("hidden");
    $("teamCards").innerHTML = ""; setError($("teamForm"), err);
  } finally { clearLoading(btn); }
}

async function loadModels() {
  const btn = $("modelBtn"); setLoading(btn, "Running (may take ~30s)…");
  try {
    const r = await api("/api/backtest?league=" + encodeURIComponent($("modelLeague").value) + "&step=5");
    if (!r.n) { $("modelResult").classList.remove("hidden"); $("modelCards").innerHTML = `<div class="muted">${r.message || "Insufficient data"}</div>`; return; }
    $("modelCards").innerHTML = [
      ["Matches tested", r.n], ["Accuracy", pct(r.accuracy)],
      ["Log loss ↓", r.log_loss.toFixed(3)], ["Brier ↓", r.brier.toFixed(3)],
      ["RPS ↓", r.rps.toFixed(3)],
    ].map(([k, v]) => `<div class="card stat" style="margin:0"><div class="stat-label">${k}</div><div class="stat-value">${v}</div></div>`).join("");
    const cm = r.confusion_matrix;
    $("modelConf").innerHTML = `<table><thead><tr><th></th><th class="num">Pred H</th><th class="num">Pred D</th><th class="num">Pred A</th></tr></thead><tbody>` +
      cm.map((row, i) => `<tr><td>Actual ${["H", "D", "A"][i]}</td>` + row.map(v => `<td class="num">${v}</td>`).join("") + "</tr>").join("") +
      `</tbody></table><div class="muted" style="margin-top:8px">${r.note || ""}</div>`;
    $("modelResult").classList.remove("hidden");
  } catch (err) {
    $("modelResult").classList.remove("hidden"); $("modelCards").innerHTML = ""; setError($("modelConf"), err);
  } finally { clearLoading(btn); }
}

/* ---------------- matches explorer ---------------- */
let MATCHES_CACHE = [];
function renderMatches(search) {
  const q = (search || "").trim().toLowerCase();
  const list = MATCHES_CACHE.filter(m => !q || m.home.toLowerCase().includes(q) || m.away.toLowerCase().includes(q));
  if (!list.length) { $("matchesWrap").innerHTML = '<div class="muted">No matches.</div>'; return; }
  $("matchesWrap").innerHTML =
    `<table><thead><tr><th>Date</th><th>Home</th><th>Away</th><th class="num">Score</th><th class="num">HT</th><th>League</th></tr></thead><tbody>` +
    list.map(m => `<tr class="match-row" data-idx="${MATCHES_CACHE.indexOf(m)}"><td>${m.date}</td><td>${m.home}</td><td>${m.away}</td>` +
      `<td class="num"><b>${m.score}</b></td><td class="num">${m.ht_score || "—"}</td><td>${m.league}</td></tr>`).join("") +
    `</tbody></table>`;
}
async function loadMatches() {
  const league = $("matchesLeague").value;
  const team = $("matchesTeam").value || null;
  const btn = $("matchesBtn"); setLoading(btn, "Loading…");
  try {
    const data = await api("/api/matches?league=" + encodeURIComponent(league) +
      (team ? "&team=" + encodeURIComponent(team) : "") + "&limit=150");
    MATCHES_CACHE = data.matches || [];
    $("matchesCount").textContent = `${data.total.toLocaleString()} matches — showing ${MATCHES_CACHE.length} newest`;
    renderMatches($("matchesSearch").value);
  } catch (err) { setError($("matchesWrap"), err); }
  finally { clearLoading(btn); }
}
function ctxHTML(title, ctx, venueLabel) {
  const f5 = (ctx.form5 || {}), s = ctx.venue_split || {};
  const pills = [...(f5.form || "")].map(ch =>
    `<span class="fp fp-${ch === "W" || ch === "D" || ch === "L" ? ch : "D"}">${ch}</span>`).join("");
  return `<div class="card" style="margin:0"><h3>${title}</h3>
    <div class="muted">Last 5 (${f5.points ?? 0} pts) · GF ${f5.goals_for ?? "—"} · GA ${f5.goals_against ?? "—"}</div>
    <div class="form-pills">${pills || "—"}</div>
    <div class="muted">${venueLabel}: P${s.played ?? 0} · ${s.w ?? 0}W ${s.d ?? 0}D ${s.l ?? 0}L · GF ${(s.gf_avg ?? 0).toFixed(2)} · GA ${(s.ga_avg ?? 0).toFixed(2)} · ${(s.pts_per_game ?? 0).toFixed(2)} pts/game</div></div>`;
}
async function openMatchDetail(m) {
  const q = new URLSearchParams({ league: m.league, date: m.date, home: m.home, away: m.away });
  const d = await api("/api/match-detail?" + q.toString());
  const h2h = d.head_to_head || {};
  const htTxt = d.home_ht_goals != null ? ` · Half-time ${d.home_ht_goals}–${d.away_ht_goals}` : "";
  $("matchDetail").innerHTML =
    `<div class="detail-score">${m.home} ${d.home_goals}–${d.away_goals} ${m.away}</div>` +
    `<div class="detail-sub">${d.league} · ${d.date}${htTxt}</div>` +
    `<div class="grid-2">${ctxHTML("🏠 " + m.home, d.home_ctx, "At home")}${ctxHTML("✈️ " + m.away, d.away_ctx, "Away")}</div>` +
    `<div class="muted" style="margin-top:14px">Head-to-head (all meetings in this league): ` +
    `${h2h.played ?? 0} played · ${h2h.home_team_wins ?? 0} home wins · ${h2h.draws ?? 0} draws · ${h2h.away_team_wins ?? 0} away wins · avg goals ${h2h.avg_goals != null ? h2h.avg_goals.toFixed(2) : "—"}</div>`;
  $("matchDetailCard").classList.remove("hidden");
  $("matchDetailCard").scrollIntoView({ behavior: "smooth", block: "start" });
}

/* ---------------- init ---------------- */
async function init() {
  try {
    META = await api("/api/meta");
  } catch (e) {
    document.body.insertAdjacentHTML("afterbegin", `<div class="error-box" style="margin:16px">Cannot reach API: ${e.message}. Is api_server.py running?</div>`);
    return;
  }
  $("dbPill").textContent = `● ${META.matches.toLocaleString()} matches · ${META.leagues.length} leagues`;
  $("chipMatches").textContent = `${META.matches.toLocaleString()} matches`;
  $("chipLeagues").textContent = `${META.leagues.length} leagues`;
  $("statMatches").textContent = META.matches.toLocaleString();
  $("statReal").textContent = META.real_matches.toLocaleString();
  $("statLeagues").textContent = META.leagues.length;
  $("statTeams").textContent = META.teams.length;

  document.querySelectorAll(".league-select").forEach(sel => fillLeagues(sel));

  // cascades
  wireCascade($("dashLeague"), [[$("dashTeam"), true]], () => loadDashboard().catch(console.error));
  wireCascade($("predLeague"), [[$("predHome"), false], [$("predAway"), false]]);
  wireCascade($("teamLeague"), [[$("teamSelect"), false]]);
  wireCascade($("leagueViewSelect"), [], () => loadLeagueView().catch(console.error));
  wireCascade($("matchesLeague"), [[$("matchesTeam"), false]], () => loadMatches().catch(console.error));
  wireCascade($("scoreLeague"), [[$("scoreHome"), false], [$("scoreAway"), false]]);
  wireCascade($("goalsLeague"), [[$("goalsHome"), false], [$("goalsAway"), false]]);
  wireCascade($("modelLeague"), []);

  // initial team fills (dispatch change handlers manually)
  for (const sel of document.querySelectorAll(".league-select")) {
    sel.dispatchEvent(new Event("change"));
  }
  await loadDashboard().catch(console.error);
  await loadLeagueView().catch(console.error);

  // data view
  const counts = Object.entries(META.counts).sort((a, b) => b[1] - a[1]);
  $("dataCounts").innerHTML = counts.length
    ? tableHTML(counts.map(([k, v]) => ({ league: k, matches: v })),
        [{ key: "league", label: "League / competition" }, { key: "matches", label: "Matches", num: true }])
    : '<div class="muted">No data yet.</div>';

  // nav
  document.querySelectorAll(".nav-item").forEach(b =>
    b.addEventListener("click", () => showView(b.dataset.view)));
  $("menuBtn").addEventListener("click", () => $("sidebar").classList.toggle("open"));

  // predictor
  $("predBtn").addEventListener("click", () => {
    const oh = parseFloat($("oddsHome").value), ox = parseFloat($("oddsDraw").value), oa = parseFloat($("oddsAway").value);
    const odds = (oh > 1 && ox > 1 && oa > 1) ? { home: oh, draw: ox, away: oa } : undefined;
    return runPredict($("predLeague"), $("predHome"), $("predAway"), $("predBtn"), (p) =>
      renderPredictInto(p, {
        wrap: $("predResult"), title: $("predTitle"), bars: $("probBars"),
        reliability: $("predReliability"), chips: $("predChips"),
        factors: $("predFactors"), markets: $("predMarkets"), topScores: $("predTopScores"),
        odds: $("predOdds"),
      }), odds ? { odds } : {}).catch(() => {});
  });

  // team
  $("teamBtn").addEventListener("click", loadTeam);

  // correct score
  $("scoreBtn").addEventListener("click", () =>
    runPredict($("scoreLeague"), $("scoreHome"), $("scoreAway"), $("scoreBtn"), (p) => {
      $("scoreTitle").textContent = `${p.home} vs ${p.away}`;
      renderHeatmap($("heatmapWrap"), p.matrix, p.home, p.away);
      $("scoreList").innerHTML = (p.top_scores || []).slice(0, 10).map(([h, a, pr]) =>
        `<div class="score-row"><span>${h} – ${a}</span><b>${pct(pr, 2)}</b></div>`).join("");
      $("scoreResult").classList.remove("hidden");
    }).catch(() => {}));

  // goals
  $("goalsBtn").addEventListener("click", () =>
    runPredict($("goalsLeague"), $("goalsHome"), $("goalsAway"), $("goalsBtn"), (p) => {
      const lines = Object.keys(p.over).sort((a, b) => a - b);
      $("goalsBars").innerHTML =
        lines.map(l => barRow(`Over ${l}`, p.over[l], "pb-slate", pct(p.over[l]))).join("") +
        lines.map(l => barRow(`Under ${l}`, p.under[l], "pb-draw", pct(p.under[l]))).join("");
      animateBars($("goalsBars"));
      const totals = {};
      p.matrix.forEach((row, i) => row.forEach((v, j) => { totals[i + j] = (totals[i + j] || 0) + v; }));
      const maxT = Math.max(...Object.values(totals), 1e-9);
      $("goalsDist").innerHTML = Object.keys(totals).sort((a, b) => a - b).map(t =>
        barRow(`${t} goals`, totals[t] / maxT * (Math.max(...Object.values(totals))) / Math.max(...Object.values(totals)), "pb-home", pct(totals[t]))
      ).join("");
      // width relative to max is handled by barRow value<=1 for over/under; fix dist widths:
      $("goalsDist").querySelectorAll(".pb-fill").forEach((el, idx) => {
        const keys = Object.keys(totals).sort((a, b) => a - b);
        el.style.width = (totals[keys[idx]] / maxT * 100).toFixed(1) + "%";
      });
      $("goalsBtts").innerHTML =
        barRow("BTTS Yes", p.btts_yes, "pb-home", pct(p.btts_yes)) +
        barRow("BTTS No", p.btts_no, "pb-draw", pct(p.btts_no));
      animateBars($("goalsBtts"));
      $("goalsResult").classList.remove("hidden");
    }).catch(() => {}));

  // matches explorer
  $("matchesBtn").addEventListener("click", loadMatches);
  $("matchesSearch").addEventListener("input", (e) => renderMatches(e.target.value));
  $("matchesWrap").addEventListener("click", (e) => {
    const tr = e.target.closest(".match-row");
    if (!tr) return;
    const m = MATCHES_CACHE[+tr.dataset.idx];
    if (m) openMatchDetail(m).catch(err => setError($("matchDetail"), err));
  });

  // models
  $("modelBtn").addEventListener("click", loadModels);

  window.addEventListener("resize", () => {
    if ($("view-dashboard").classList.contains("active")) loadDashboard().catch(() => {});
  });
}

init();
