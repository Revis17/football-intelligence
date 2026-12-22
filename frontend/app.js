/* Football Intelligence — premium frontend (vanilla JS)
   Views: dashboard · predictor (donut + odds EV) · team · standings ·
   matches explorer + detail · correct score · goals · models · data.
   Extras: ⌘K command palette, toasts, skeleton loaders, team avatars. */
"use strict";
const $ = (id) => document.getElementById(id);
const pct = (p, d = 1) => (p * 100).toFixed(d) + "%";
/* Escape server/provider strings before innerHTML interpolation (XSS guard). */
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
let META = null;
let MATCHES_CACHE = [];

/* Sponsor slots config.
   Currently: labelled house placeholders ("Your brand here").
   Direct sponsor: set slots[id] = { brand: "Acme", text: "...", url: "https://..." }.
   Google AdSense (after approval on your own domain): set adsenseClient to your
   publisher id ("ca-pub-...") and each slots[id] to its Ad Slot ID string. */
const SPONSOR_CONFIG = {
  adsenseClient: null,
  slots: { adTop: null, adDash: null, adFoot: null },
};
function renderSponsors() {
  const house = `<div class="ad-box"><div class="ad-label">Sponsored</div>
    <div class="ad-title">Your brand here</div>
    <div class="ad-sub">Reach football fans every matchday · <a href="https://github.com/Revis17/football-intelligence" target="_blank" rel="noopener">Sponsor this app</a></div></div>`;
  for (const id of ["adTop", "adDash", "adFoot"]) {
    const el = document.getElementById(id);
    if (!el) continue;
    const cfg = SPONSOR_CONFIG.slots[id];
    if (SPONSOR_CONFIG.adsenseClient && cfg) {
      el.innerHTML = `<div class="ad-label" style="text-align:center;margin-bottom:6px">Sponsored</div>` +
        `<ins class="adsbygoogle" style="display:block" data-ad-client="${SPONSOR_CONFIG.adsenseClient}" data-ad-slot="${cfg}" data-ad-format="auto" data-full-width-responsive="true"></ins>`;
    } else if (cfg && cfg.brand) {
      const safeUrl = cfg.url && /^https?:\/\//i.test(cfg.url) ? esc(cfg.url) : null;
      el.innerHTML = `<div class="ad-box"><div class="ad-label">Sponsored</div>
        <div class="ad-title">${esc(cfg.brand)}</div>
        <div class="ad-sub">${esc(cfg.text || "")} ${safeUrl ? `<a href="${safeUrl}" target="_blank" rel="noopener sponsored">Visit sponsor →</a>` : ""}</div></div>`;
    } else {
      el.innerHTML = house;
    }
  }
  if (SPONSOR_CONFIG.adsenseClient) {
    const s = document.createElement("script");
    s.async = true;
    s.src = `https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=${SPONSOR_CONFIG.adsenseClient}`;
    s.crossOrigin = "anonymous";
    document.head.appendChild(s);
    setTimeout(() => { (window.adsbygoogle = window.adsbygoogle || []).push({}); }, 400);
  }
}

async function api(path, options) {
  const attempt = async () => {
    const opts = { ...(options || {}) };
    const tok = localStorage.getItem("fi_api_token");
    if (tok) opts.headers = { ...(opts.headers || {}), "X-API-Token": tok };
    return fetch(path, opts);
  };
  let res = await attempt();
  if (res.status === 401) {
    const tok = prompt("This deployment requires an API token (X-API-Token). Enter it (stored only in this browser):");
    if (tok) {
      localStorage.setItem("fi_api_token", tok.trim());
      res = await attempt();
    }
  }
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

function toast(msg, kind = "ok") {
  const el = document.createElement("div");
  el.className = "toast " + kind;
  el.textContent = msg;
  $("toastWrap").appendChild(el);
  setTimeout(() => el.remove(), 3600);
}
function setError(container, err) {
  container.innerHTML = `<div class="error-box">⚠ ${esc(err.message || err)}</div>`;
}
function setLoading(btn, text) {
  if (btn) { btn.disabled = true; btn.dataset.orig = btn.textContent; btn.textContent = text; }
}
function clearLoading(btn) {
  if (btn) { btn.disabled = false; if (btn.dataset.orig) btn.textContent = btn.dataset.orig; }
}

/* ---------------- team avatars & pills ---------------- */
const AVATAR_GRADS = [
  "linear-gradient(135deg,#6366F1,#8B5CF6)", "linear-gradient(135deg,#0891B2,#22D3EE)",
  "linear-gradient(135deg,#E11D48,#FB7185)", "linear-gradient(135deg,#D97706,#F59E0B)",
  "linear-gradient(135deg,#059669,#34D399)", "linear-gradient(135deg,#2563EB,#60A5FA)",
  "linear-gradient(135deg,#9333EA,#C084FC)", "linear-gradient(135deg,#0D9488,#2DD4BF)",
];
function avatar(name, cls = "", crestUrl = null) {
  const words = String(name).split(/\s+/).filter(w => !/^(fc|afc|cf|sc|sk|fk|if|bk)$/i.test(w));
  const initials = ((words[0] || "?")[0] + (words[1] ? words[1][0] : "")).toUpperCase();
  let hash = 0;
  for (const ch of String(name)) hash += ch.charCodeAt(0);
  const bg = AVATAR_GRADS[hash % AVATAR_GRADS.length];
  const img = crestUrl ? `<img class="crest" src="${esc(crestUrl)}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()"/>` : "";
  return `<span class="badge-wrap avatar ${cls}${crestUrl ? " has-crest" : ""}" style="background:${bg}">${esc(initials)}${img}</span>`;
}
function crestOf(name) {
  return (META && META.team_crests && META.team_crests[name]) || null;
}
function formPills(s, small = false) {
  return [...(s || "")].map(ch =>
    `<span class="fp ${small ? "fp-sm" : ""} fp-${ch === "W" || ch === "D" || ch === "L" ? ch : "D"}">${ch}</span>`).join("");
}

/* ---------------- selects ---------------- */
function fillLeagues(selectEl, preferred) {
  const leagues = META.leagues || [];
  selectEl.innerHTML = leagues.map(l => `<option>${esc(l)}</option>`).join("");
  const wanted = preferred || "Premier League";
  selectEl.value = leagues.includes(wanted) ? wanted : (leagues[0] || "");
}
async function fillTeams(league, selectEl, keepValue) {
  const data = await api("/api/teams?league=" + encodeURIComponent(league));
  const teams = data.teams || [];
  selectEl.innerHTML = teams.map(t => `<option>${esc(t)}</option>`).join("");
  if (keepValue && teams.includes(keepValue)) selectEl.value = keepValue;
  return teams;
}
function wireCascade(leagueEl, teamEls, onChange) {
  leagueEl.addEventListener("change", async () => {
    const league = leagueEl.value;
    for (const [el, keep] of teamEls) {
      await fillTeams(league, el, keep ? el.value : null);
      if (el.id === "matchesTeam") {
        el.insertAdjacentHTML("afterbegin", '<option value="">All teams</option>');
        el.value = "";
      }
    }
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

/* ---------------- standings ---------------- */
function standingsHTML(table, leagueName) {
  const applyZones = table.length >= 14 && !/^UEFA/i.test(leagueName || "");
  const zoneCls = (i) => {
    if (!applyZones) return "";
    if (i < 4) return "zone-ucl";
    if (i === 4) return "zone-uel";
    if (i === 5) return "zone-uecl";
    if (i >= table.length - 3) return "zone-rel";
    return "";
  };
  const head = `<div class="stand-row head"><span>#</span><span></span><span>Team</span>` +
    `<span class="num">P</span><span class="num stand-hide-m">W</span><span class="num stand-hide-m">D</span>` +
    `<span class="num stand-hide-m">L</span><span class="num stand-hide-m">GF</span><span class="num stand-hide-m">GA</span>` +
    `<span class="num">GD</span><span class="num">Pts</span><span class="stand-hide-m">Form</span></div>`;
  const rows = table.map((r, i) => {
    const gd = r.GD >= 0 ? "+" + r.GD : r.GD;
    return `<div class="stand-row">${zoneCls(i) ? `<span class="zone ${zoneCls(i)}"></span>` : ""}` +
      `<span class="stand-pos">${i + 1}</span>${avatar(r.team, "", r.crest_url)}` +
      `<span class="stand-team"><span>${esc(r.team)}</span></span>` +
      `<span class="num">${r.P}</span><span class="num stand-hide-m">${r.W}</span><span class="num stand-hide-m">${r.D}</span>` +
      `<span class="num stand-hide-m">${r.L}</span><span class="num stand-hide-m">${r.GF}</span><span class="num stand-hide-m">${r.GA}</span>` +
      `<span class="num">${gd}</span><span class="num stand-pts">${r.Pts}</span>` +
      `<span class="stand-hide-m">${formPills(r.form5, true)}</span></div>`;
  }).join("");
  return head + rows;
}

/* ---------------- tables / bars / donut ---------------- */
function tableHTML(rows, cols) {
  const head = cols.map(c => `<th class="${c.num ? "num" : ""}">${c.label}</th>`).join("");
  const body = rows.map(r => "<tr>" + cols.map(c => {
    const v = r[c.key];
    return `<td class="${c.num ? "num" : ""}">${c.fmt ? c.fmt(v) : esc(v)}</td>`;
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
function renderDonut(container, probs) {
  const C = 2 * Math.PI * 70;
  const segs = [
    { key: "home", color: "#818CF8", label: "Home win" },
    { key: "draw", color: "#94A3B8", label: "Draw" },
    { key: "away", color: "#FB7185", label: "Away win" },
  ];
  let offset = 0;
  const segHtm = segs.map(s => {
    const len = Math.max(0, (probs[s.key] || 0)) * C;
    const el = `<circle class="donut-seg" data-len="${len}" data-off="${-offset}" cx="95" cy="95" r="70"
      fill="none" stroke="${s.color}" stroke-width="19" stroke-dasharray="0 ${C}" stroke-dashoffset="${-offset}"/>`;
    offset += len;
    return el;
  }).join("");
  const best = segs.reduce((a, b) => (probs[b.key] > probs[a.key] ? b : a));
  container.innerHTML =
    `<svg width="190" height="190" viewBox="0 0 190 190">
       <circle cx="95" cy="95" r="70" fill="none" stroke="rgba(255,255,255,.06)" stroke-width="19"/>
       ${segHtm}
     </svg>
     <div class="donut-center"><div class="donut-pct">${pct(probs[best.key], 0)}</div>
     <div class="donut-lab">${best.label}</div></div>`;
  container.querySelectorAll(".donut-seg").forEach(c => {
    requestAnimationFrame(() => requestAnimationFrame(() => {
      c.setAttribute("stroke-dasharray", `${c.dataset.len} ${C - parseFloat(c.dataset.len)}`);
      c.setAttribute("stroke-dashoffset", c.dataset.off);
    }));
  });
  return segs;
}

/* ---------------- heatmap & charts ---------------- */
function lerpColor(a, b, t) { return a.map((v, i) => Math.round(v + (b[i] - v) * t)); }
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
  container.innerHTML = html + "</div>";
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
  const maxV = Math.max(3, ...s1, ...s2);
  ctx.font = "11px Inter, sans-serif";
  for (let g = 0; g <= 3; g++) {
    const y = pad.t + (ch * g) / 3;
    ctx.strokeStyle = "rgba(148,163,184,.12)"; ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(W - pad.r, y); ctx.stroke();
    ctx.fillStyle = "#8B93A7"; ctx.textAlign = "right"; ctx.fillText((maxV * (1 - g / 3)).toFixed(0), pad.l - 8, y + 4);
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
  league: ["Standings", "Latest-season tables across Europe."],
  matches: ["Match Center", "Completed, live and upcoming — tap a match for full detail."],
  following: ["Following", "Your teams, your view — saved in this browser."],
  news: ["News", "Latest headlines from BBC Sport and The Guardian."],
  teamsall: ["All Teams", "Every club in the database — tap a team for its profile."],
  montecarlo: ["Monte Carlo Lab", "Seeded simulation of your fixture."],
  players: ["Player Statistics", "Only shown when a player provider supplies verified data."],
  api: ["API & Sync", "Providers, coverage and synchronization."],
  scores: ["Correct Score Explorer", "Full scoreline probability grid."],
  goals: ["Goals Probability", "Totals, over/under and BTTS."],
  models: ["Model Performance", "Chronological out-of-sample backtest."],
  data: ["Data & Leagues", "What is in your local database."],
  support: ["Support with Crypto", "Donate or pay a sponsorship in BTC, ETH, USDT or LTC."],
  privacy: ["Privacy Policy", "What this app collects (spoiler: nothing)."],
  about: ["About", "Open-source football probability engine."],
};
function showView(name) {
  document.querySelectorAll(".view").forEach(v => v.classList.remove("active"));
  $("view-" + name).classList.add("active");
  document.querySelectorAll(".nav-item").forEach(b => b.classList.toggle("active", b.dataset.view === name));
  const [t, s] = VIEW_TITLES[name] || [name, ""];
  $("viewTitle").textContent = t; $("viewSub").textContent = s;
  window.scrollTo({ top: 0 });
}

async function loadCompStrip() {
  const host = $("dashCompStrip");
  if (!host) return;
  try {
    const data = await api("/api/competitions");
    const comps = (data.competitions || []).filter(c => c.logo_url).sort((a, b) => b.matches - a.matches).slice(0, 12);
    host.innerHTML = comps.map(c => '<button type="button" class="comp-chip" data-comp-league="' + esc(c.name) + '" title="' + esc(c.name) + '"><img src="' + esc(c.logo_url) + '" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()"/>' + esc(c.name) + '</button>').join("");
    host.querySelectorAll("[data-comp-league]").forEach(b => b.addEventListener("click", () => {
      $("dashLeague").value = b.dataset.compLeague;
      $("dashLeague").dispatchEvent(new Event("change", { bubbles: true }));
    }));
  } catch (e) { host.innerHTML = ""; }
}

let DS_IDX = 0, DS_TIMER = null;
function dsGo(i) {
  const track = $("dsTrack"); if (!track) return;
  const slides = track.children;
  const n = slides.length;
  if (!n) return;
  DS_IDX = ((i % n) + n) % n;
  const slide = slides[DS_IDX];
  if (slide) track.scrollTo({ left: slide.offsetLeft - 20, behavior: "smooth" });
  document.querySelectorAll("#dsDots .ds-dot").forEach((d, k) => d.classList.toggle("active", k === DS_IDX));
}
function dsNearest() {
  const track = $("dsTrack"); if (!track || !track.children.length) return 0;
  let best = 0, bestDist = Infinity;
  for (let i = 0; i < track.children.length; i++) {
    const dist = Math.abs(track.children[i].offsetLeft - 20 - track.scrollLeft);
    if (dist < bestDist) { bestDist = dist; best = i; }
  }
  return best;
}
function dsSyncDots() {
  DS_IDX = dsNearest();
  document.querySelectorAll("#dsDots .ds-dot").forEach((d, k) => d.classList.toggle("active", k === DS_IDX));
}
function dsAuto() {
  if (DS_TIMER) clearInterval(DS_TIMER);
  if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  DS_TIMER = setInterval(() => { if ($("view-dashboard").classList.contains("active")) dsGo(DS_IDX + 1); }, 4500);
}
async function loadDashboardSlider() {
  const track = $("dsTrack"); if (!track) return;
  const dots = $("dsDots");
  dots.innerHTML = "";
  for (let i = 0; i < track.children.length; i++) {
    const b = document.createElement("button"); b.type = "button"; b.className = "ds-dot" + (i === 0 ? " active" : "");
    b.setAttribute("aria-label", "Go to slide " + (i + 1));
    b.addEventListener("click", () => { dsGo(i); dsAuto(); });
    dots.appendChild(b);
  }
  $("dsPrev")?.addEventListener("click", () => { dsGo(DS_IDX - 1); dsAuto(); });
  $("dsNextBtn")?.addEventListener("click", () => { dsGo(DS_IDX + 1); dsAuto(); });
  try {
    const d = await api("/api/insights");
    const hot = (d.hottest_form || []).slice(0, 3);
    $("dsForm").innerHTML = hot.length ? hot.map(r => '<div class="score-row" style="border:none;padding:3px 0">' + avatar(r.team, "", r.crest_url) + '<span>' + esc(r.team) + ' <span class="muted">· ' + esc(r.league) + '</span></span><b>' + esc(r.detail) + '</b></div>').join("") : '<span class="muted">No data</span>';
  } catch (e) { const el = $("dsForm"); if (el) el.innerHTML = '<span class="muted">Unavailable</span>'; }
  try {
    const up = await api("/api/match-center?league=All&status=upcoming&limit=30");
    const ms = (up.matches || []).slice(0, 3);
    $("dsNext").innerHTML = ms.length ? ms.map(m => '<div class="score-row" style="border:none;padding:3px 0">' + avatar(m.home, "", m.home_crest) + '<span>' + esc(m.home) + ' vs ' + esc(m.away) + '</span><b>' + esc(m.date) + '</b></div>').join("") : '<span class="muted">No upcoming fixtures in data</span>';
  } catch (e) { const el = $("dsNext"); if (el) el.innerHTML = '<span class="muted">Unavailable</span>'; }
  track.addEventListener("scroll", () => {
    window._dsScrollRaf = window._dsScrollRaf || 0;
    if (window._dsScrollRaf) return;
    window._dsScrollRaf = requestAnimationFrame(() => { window._dsScrollRaf = 0; dsSyncDots(); });
  }, { passive: true });
  dsGo(0); dsAuto();
}

async function loadDashboard() {
  const league = $("dashLeague").value;
  await fillTeams(league, $("dashTeam"), $("dashTeam").value);
  const data = await api("/api/league?league=" + encodeURIComponent(league));
  $("dashStandings").innerHTML = data.table.length ? standingsHTML(data.table, league)
    : '<div class="muted">No matches for this league yet.</div>';
  const dLogo = $("dashCompLogo");
  if (data.logo_url) { dLogo.src = data.logo_url; dLogo.classList.remove("hidden"); dLogo.onerror = () => dLogo.classList.add("hidden"); }
  else dLogo.classList.add("hidden");
  $("dashSeasonNote").textContent = data.season || "";
  if ($("dashTeam").value) {
    const team = await post("/api/team", { league, team: $("dashTeam").value }).catch(() => null);
    if (team) drawLineChart($("dashChart"), team.series.dates, team.series.goals_for, team.series.goals_against);
  }
}

let LIVE_MODE = true;
function renderExtremes(table) {
  const byGF = [...table].sort((a, b) => b.GF - a.GF).slice(0, 5);
  const byGA = [...table].sort((a, b) => a.GA - b.GA).slice(0, 5);
  const mini = (title, list, key) =>
    `<div><h3 style="margin-top:18px">${title}</h3>` +
    list.map(r => `<div class="score-row">${avatar(r.team, "", r.crest_url)}<span>${esc(r.team)}</span><b>${r[key]}</b></div>`).join("") + `</div>`;
  $("leagueExtremes").innerHTML = table.length
    ? `<div class="grid-2">${mini("⚽ Best attack (goals for)", byGF, "GF")}${mini("🧱 Best defence (fewest conceded)", byGA, "GA")}</div>` : "";
}

async function loadLeagueView() {
  const league = $("leagueViewSelect").value;
  let seasonParam = $("leagueSeason") ? $("leagueSeason").value : "";
  try {
    const sd = await api("/api/seasons?league=" + encodeURIComponent(league));
    const seasons = sd.seasons || [];
    const cur = $("leagueSeason").value;
    $("leagueSeason").innerHTML = '<option value="">Latest season</option>' +
      seasons.map(s => `<option value="${s}">${s}</option>`).join("");
    $("leagueSeason").value = seasons.includes(cur) ? cur : "";
    seasonParam = $("leagueSeason").value;
  } catch (e) { /* season picker optional */ }
  const asOf = $("leagueAsOf") ? $("leagueAsOf").value : "";
  if (LIVE_MODE && !asOf) {
    const season = seasonParam ? seasonParam.replace("/", "-") : "2026-27";
    try {
      const live = await api("/api/standings/live?league=" + encodeURIComponent(league) +
        "&season=" + encodeURIComponent(season));
      const rows = (live.rows || []).map(r => ({
        team: r.team, P: r.P, W: r.W, D: r.D, L: r.L, GF: r.GF, GA: r.GA, GD: r.GD,
        Pts: r.Pts, form5: r.form5 || "", crest_url: r.crest_url || null,
      }));
      $("leagueStandings").innerHTML = rows.length ? standingsHTML(rows, league) : '<div class="muted">No live data.</div>';
      $("leagueSeasonNote").textContent = `🔴 LIVE ${live.season} standings from Wikipedia · fetched ${live.fetched_at} UTC · editors usually update within hours of matches.`;
      $("leagueCards").style.display = "none";
      renderExtremes(rows);
      return;
    } catch (err) {
      toast("Live standings unavailable — showing local data", "err");
      LIVE_MODE = false;
      $("liveBtn").textContent = "🔴 Live standings";
    }
  }
  $("leagueCards").style.display = "";
  const data = await api("/api/league?league=" + encodeURIComponent(league) +
    (seasonParam ? "&season=" + encodeURIComponent(seasonParam) : "") +
    (asOf ? "&as_of=" + encodeURIComponent(asOf) : ""));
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
  $("leagueStandings").innerHTML = data.table.length ? standingsHTML(data.table, league) : '<div class="muted">No data.</div>';
  $("leagueSeasonNote").textContent = asOf
    ? `🕰 Time Machine — standings as of ${asOf} (${data.season || ""})`
    : (data.season
      ? `Standings: ${data.season} (${data.season_matches ?? data.table.length} matches) · summary cards cover all imported seasons. Side bars: indigo = Champions League places, orange = Europa League, teal = Conference League, rose = relegation.` : "");
  const _ps = data.table.map(r => r.P);
  if (_ps.length && Math.max(..._ps) - Math.min(..._ps) > 3) {
    $("leagueSeasonNote").textContent += " · ⚠ local snapshot incomplete (played counts vary) — use Live (top right) for the current table.";
  }
  const lLogo = $("leagueCompLogo");
  if (data.logo_url) { lLogo.src = data.logo_url; lLogo.classList.remove("hidden"); lLogo.onerror = () => lLogo.classList.add("hidden"); }
  else lLogo.classList.add("hidden");
  renderExtremes(data.table);
}

function renderPredictInto(payload, els) {
  window._lastPred = payload;
  if (els.dl) els.dl.classList.remove("hidden");
  const p = payload.probs;
  els.title.textContent = `${payload.home} vs ${payload.away}`;
  const segs = renderDonut(els.donut, p);
  els.legend.innerHTML = segs.map(s =>
    `<div class="legend-row"><span class="legend-dot" style="background:${s.color}"></span>${s.label}<b>${pct(p[s.key])}</b></div>`).join("");
  const rel = payload.reliability || {};
  const cls = rel.level === "High data reliability" ? "badge-high" :
    rel.level === "Low data reliability" ? "badge-low" : "badge-moderate";
  els.reliability.innerHTML = `<span class="badge ${cls}">● ${rel.level || "—"} · score ${rel.score ?? "—"}</span>`;
  els.chips.innerHTML =
    `<span class="chip">λ home ${payload.lambda_home.toFixed(2)}</span>` +
    `<span class="chip">λ away ${payload.lambda_away.toFixed(2)}</span>` +
    `<span class="chip">Elo diff ${payload.elo_diff >= 0 ? "+" : ""}${Math.round(payload.elo_diff)}</span>` +
    `<span class="chip">Prior matches H ${payload.n_prior_home} · A ${payload.n_prior_away}</span>` +
    (payload.context && payload.context.available
      ? `<span class="chip">Rest ${payload.context.rest_days_home ?? "—"}d / ${payload.context.rest_days_away ?? "—"}d</span>` +
        `<span class="chip">Last 14d ${payload.context.matches_last_14d_home} / ${payload.context.matches_last_14d_away} games</span>`
      : "");
  if (els.h2h) {
    const fh = payload.form_home || {}, fa = payload.form_away || {};
    els.h2h.innerHTML =
      `<div class="h2h-row">${avatar(payload.home, "", crestOf(payload.home))}<span><b>${esc(payload.home)}</b> <span class="muted">${fh.points ?? 0} pts · GF ${fh.goals_for ?? "—"}</span></span><span style="margin-left:auto">${formPills(fh.form)}</span></div>` +
      `<div class="h2h-row">${avatar(payload.away, "", crestOf(payload.away))}<span><b>${esc(payload.away)}</b> <span class="muted">${fa.points ?? 0} pts · GF ${fa.goals_for ?? "—"}</span></span><span style="margin-left:auto">${formPills(fa.form)}</span></div>`;
  }
  if (els.mc && payload.montecarlo_quick) {
    const mc = payload.montecarlo_quick;
    const maxDiff = Math.max(...Object.keys(mc.probs).map(k => Math.abs(mc.probs[k] - p[k])));
    els.mc.innerHTML = `🎲 <b style="color:#E6EAF2">Supercomputer</b> · ${mc.n.toLocaleString()} seeded sims: H ${pct(mc.probs.home)} · D ${pct(mc.probs.draw)} · A ${pct(mc.probs.away)} — ` +
      (maxDiff < 0.04 ? "agrees with the ensemble ✓" : `differs from ensemble by up to ${pct(maxDiff, 0)}`);
  }
  if (els.briefing && payload.briefing) {
    els.briefing.innerHTML = payload.briefing.map(s => `<p style="margin:0 0 7px">${esc(s)}</p>`).join("");
  }
  els.factors.innerHTML = `<ul class="factors">${(payload.factors || []).map(f => `<li>${esc(f)}</li>`).join("")}</ul>`;
  const o25 = payload.over["2.5"], u25 = payload.under["2.5"];
  els.markets.innerHTML =
    barRow("Over 2.5", o25, "pb-slate", pct(o25)) +
    barRow("Under 2.5", u25, "pb-draw", pct(u25)) +
    barRow("BTTS Yes", payload.btts_yes, "pb-home", pct(payload.btts_yes)) +
    barRow("BTTS No", payload.btts_no, "pb-draw", pct(payload.btts_no));
  animateBars(els.markets);
  els.topScores.innerHTML = (payload.top_scores || []).slice(0, 8).map(([h, a, pr], i) =>
    `<div class="score-row"><span class="rank">${i + 1}</span><span>${h} – ${a}</span><b>${pct(pr, 2)}</b></div>`).join("");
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
    toast(`Prediction ready: ${payload.home} vs ${payload.away}`);
    return payload;
  } catch (err) {
    toast(err.message || "Prediction failed", "err");
    throw err;
  } finally { clearLoading(btn); }
}

async function loadTeam() {
  const league = $("teamLeague").value, team = $("teamSelect").value;
  const btn = $("teamBtn"); setLoading(btn, "Loading…");
  try {
    const t = await post("/api/team", { league, team });
    const f5 = t.form5 || {}, h = t.home || {}, a = t.away || {};
    $("teamHero").innerHTML =
      `<div style="display:flex;align-items:center;gap:16px;flex-wrap:wrap">${avatar(team, "avatar-lg", t.crest_url)}` +
      `<div><div style="font-size:24px;font-weight:800;letter-spacing:-.02em">${esc(team)}</div>` +
      `<div class="muted">${esc(league)} · Elo ${t.elo ? Math.round(t.elo) : "—"} · played ${t.played ?? "—"}</div>` +
      `<button class="btn-ghost follow-star ${isFollowing(team) ? "following" : ""}" data-follow-star="${esc(team)}" type="button">${isFollowing(team) ? "★ Following" : "☆ Follow"}</button></div>` +
      `<div style="margin-left:auto;text-align:right"><div class="muted" style="font-size:11px;font-weight:700;letter-spacing:.08em">LAST 5</div>` +
      `<div class="form-pills" style="margin:6px 0 0">${formPills(f5.form)}</div></div></div>`;
    $("teamCards").innerHTML = [
      ["Goals / game", t.gf_avg?.toFixed(2)], ["Conceded / game", t.ga_avg?.toFixed(2)],
      ["Home pts/game", h.pts_per_game?.toFixed(2)], ["Away pts/game", a.pts_per_game?.toFixed(2)],
      ["xG / game", t.xg_avg != null ? t.xg_avg.toFixed(2) : "n/a"],
      ["Rest days", t.rest_days != null ? Math.round(t.rest_days) : "—"],
    ].map(([k, v]) => `<div class="card stat" style="margin:0"><div class="stat-label">${k}</div><div class="stat-value">${v ?? "—"}</div></div>`).join("");
    const mom = t.momentum || {}, def = (t.defence || {}).overall || {}, att = t.attack || {};
    $("teamSplits").innerHTML =
      `🏠 Home: P${h.played ?? 0} · ${h.w ?? 0}W ${h.d ?? 0}D ${h.l ?? 0}L · GF ${(h.gf_avg ?? 0).toFixed(2)} · GA ${(h.ga_avg ?? 0).toFixed(2)}<br>` +
      `✈️ Away: P${a.played ?? 0} · ${a.w ?? 0}W ${a.d ?? 0}D ${a.l ?? 0}L · GF ${(a.gf_avg ?? 0).toFixed(2)} · GA ${(a.ga_avg ?? 0).toFixed(2)}` +
      `<div style="margin-top:14px;border-top:1px solid rgba(148,163,184,.12);padding-top:12px">` +
      `<b style="color:#fff">Momentum index: ${mom.index ?? "—"}</b> <span class="muted">(${Object.entries(mom.components || {}).map(([k, c]) => `${k} ${c.value}`).join(" · ") || "insufficient data"})</span><br>` +
      `<span class="muted">🧱 Clean sheets ${def.clean_sheet_pct != null ? pct(def.clean_sheet_pct, 0) : "—"} · conceded ${def.conceded_per_match ?? "—"}/game` +
      `${def.opponent_shots_per_match != null ? ` · opp shots ${def.opponent_shots_per_match}/game` : " · opp shots n/a in data"}<br>` +
      `⚽ Goals ${att.goals_per_match ?? "—"}/game · xG ${att.xg_per_match ?? "n/a"} · conversion ${att.conversion_rate ?? "n/a"} · scored in ${att.scored_in_pct != null ? pct(att.scored_in_pct, 0) : "—"}</span></div>`;
    $("teamResults").innerHTML = (t.recent_results && t.recent_results.length)
      ? `<div class="muted" style="margin-bottom:8px">${t.recent_results.length} matches in local data (newest last in list → scroll)</div>` +
        t.recent_results.map(r => {
          const [gf, ga] = r.score.split("–").map(Number);
          const win = r.result === "W";
          return `<div class="score-row">${avatar(r.opponent, "", r.opponent_crest)}<span>${r.venue === "H" ? "vs" : "@"} ${esc(r.opponent)} <span class="muted">· ${esc(r.date)}</span></span>` +
            `<b>${r.score}</b><span class="fp ${win ? "" : ""} fp-${r.result}">${r.result}</span></div>`;
        }).join("")
      : '<div class="muted">No recent matches.</div>';
    $("teamResult").classList.remove("hidden");
    requestAnimationFrame(() => drawLineChart($("teamChart"), t.series.dates, t.series.goals_for, t.series.goals_against));
  } catch (err) {
    $("teamResult").classList.remove("hidden");
    $("teamCards").innerHTML = ""; setError($("teamHero"), err);
  } finally { clearLoading(btn); }
}

async function loadInsights() {
  try {
    const d = await api("/api/insights");
    const col = (title, rows) => `<div><h3 style="margin-top:6px">${title}</h3>` +
      (rows && rows.length
        ? rows.map(r => `<div class="score-row">${avatar(r.team, "", r.crest_url)}<span>${esc(r.team)} <span class="muted">· ${esc(r.league)}</span></span><b>${esc(r.detail)}</b></div>`).join("")
        : '<div class="muted">No data</div>') + `</div>`;
    $("dashInsights").innerHTML =
      `<div class="grid-2">${col("🔥 Hottest form (last 5)", d.hottest_form)}${col("⚽ Best attack (last 10)", d.best_attack)}</div>` +
      `<div class="grid-2" style="margin-top:6px">${col("🧱 Best defence (last 10)", d.best_defence)}${col("📈 Momentum risers (form vs table)", d.risers)}</div>` +
      `<div style="margin-top:6px">${col("📉 Momentum fallers (form vs table)", d.fallers)}</div>`;
  } catch (e) {
    $("dashInsights").innerHTML = '<div class="muted">Insights unavailable.</div>';
  }
}

function downloadPredictionCsv() {
  const p = window._lastPred;
  if (!p) return;
  const rows = [["market", "probability"]];
  rows.push(["home_win", p.probs.home], ["draw", p.probs.draw], ["away_win", p.probs.away]);
  Object.entries(p.over || {}).forEach(([k, v]) => rows.push([`over_${k}`, v]));
  Object.entries(p.under || {}).forEach(([k, v]) => rows.push([`under_${k}`, v]));
  rows.push(["btts_yes", p.btts_yes], ["btts_no", p.btts_no]);
  rows.push(["lambda_home", p.lambda_home], ["lambda_away", p.lambda_away]);
  (p.top_scores || []).forEach(([h, a, pr]) => rows.push([`score_${h}-${a}`, pr]));
  if (p.montecarlo_quick) {
    rows.push(["mc_home", p.montecarlo_quick.probs.home],
              ["mc_draw", p.montecarlo_quick.probs.draw], ["mc_away", p.montecarlo_quick.probs.away]);
  }
  const csv = rows.map(r => r.join(",")).join("\n");
  const blob = new Blob([`# ${p.home} vs ${p.away} (${p.league})\n` + csv], { type: "text/csv" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `prediction-${p.home.replace(/\W+/g, "-")}-vs-${p.away.replace(/\W+/g, "-")}.csv`;
  a.click();
  URL.revokeObjectURL(a.href);
  toast("Prediction CSV downloaded");
}

/* ---------------- matches explorer ---------------- */
function renderMatches(search) {
  const q = (search || "").trim().toLowerCase();
  const list = MATCHES_CACHE.filter(m => !q || m.home.toLowerCase().includes(q) || m.away.toLowerCase().includes(q));
  if (!list.length) { $("matchesWrap").innerHTML = '<div class="muted">No matches.</div>'; return; }
  const fmtScore = (m) => { const [h, a] = String(m.score).split("–"); return [h, a]; };
  $("matchesWrap").innerHTML = list.map(m => {
    const [hg, ag] = fmtScore(m).map(Number);
    const d = new Date(m.date + "T00:00:00");
    const day = d.toLocaleDateString(undefined, { day: "2-digit" });
    const mon = d.toLocaleDateString(undefined, { month: "short", year: "numeric" });
    return `<div class="match-card" data-idx="${MATCHES_CACHE.indexOf(m)}">
      <div class="match-date">${day}<br/>${mon}</div>
      <div class="match-teams">
        <div class="match-team ${hg < ag ? "loser" : ""}">${avatar(m.home, "", m.home_crest)}<span>${esc(m.home)}</span><span class="score">${isNaN(hg) ? "–" : hg}</span></div>
        <div class="match-team ${ag < hg ? "loser" : ""}">${avatar(m.away, "", m.away_crest)}<span>${esc(m.away)}</span><span class="score">${isNaN(ag) ? "–" : ag}</span></div>
      </div>
      <div style="display:flex;flex-direction:column;gap:8px;align-items:flex-end">
        <span class="match-league">${m.comp_logo ? `<img class="comp-logo" style="height:15px;vertical-align:-2px;margin-right:6px" src="${esc(m.comp_logo)}" alt="" loading="lazy" onerror="this.remove()"/>` : ""}${esc(m.league)}${m.ht_score ? " · HT " + esc(m.ht_score) : ""}</span>
        <button class="btn-primary predict-mini" data-predict-idx="${MATCHES_CACHE.indexOf(m)}">Predict</button>
      </div>
    </div>`;
  }).join("");
}
let MATCH_STATUS = "completed";
async function loadMatches() {
  const league = $("matchesLeague").value;
  const team = $("matchesTeam").value || null;
  const btn = $("matchesBtn"); setLoading(btn, "Loading…");
  try {
    const data = await api("/api/match-center?league=" + encodeURIComponent(league) +
      "&status=" + encodeURIComponent(MATCH_STATUS) + "&limit=150");
    MATCHES_CACHE = data.matches || [];
    $("matchesCount").textContent = data.note
      ? data.note
      : `${data.total.toLocaleString()} matches — showing ${MATCHES_CACHE.length} newest. Tap a match for details.`;
    renderMatches($("matchesSearch").value);
    if (team) {
      // match-center is league-wide; filter client-side by team when set
      if (MATCH_STATUS === "completed") {
        MATCHES_CACHE = MATCHES_CACHE.filter(m => m.home === team || m.away === team);
        renderMatches($("matchesSearch").value);
      }
    }
  } catch (err) { setError($("matchesWrap"), err); }
  finally { clearLoading(btn); }
}
async function goPredict(league, home, away) {
  showView("predictor");
  $("predLeague").value = league;
  await fillTeams(league, $("predHome"), home);
  await fillTeams(league, $("predAway"), away);
  $("predHome").value = home;
  $("predAway").value = away;
  $("predBtn").click();
}
async function openTeamProfile(name, leagueHint) {
  let league = leagueHint;
  if (!league) {
    const data = await api("/api/matches?team=" + encodeURIComponent(name) + "&limit=1");
    league = (data.matches && data.matches[0] && data.matches[0].league) || $("teamLeague").value;
  }
  $("teamLeague").value = league;
  await fillTeams(league, $("teamSelect"), name);
  showView("team");
  loadTeam();
}
function ctxHTML(title, ctx, venueLabel) {
  const f5 = (ctx.form5 || {}), s = ctx.venue_split || {};
  return `<div class="card" style="margin:0"><h3>${esc(title)}</h3>
    <div class="muted">Last 5 (${f5.points ?? 0} pts) · GF ${f5.goals_for ?? "—"} · GA ${f5.goals_against ?? "—"}</div>
    <div class="form-pills">${formPills(f5.form) || "—"}</div>
    <div class="muted">${venueLabel}: P${s.played ?? 0} · ${s.w ?? 0}W ${s.d ?? 0}D ${s.l ?? 0}L · GF ${(s.gf_avg ?? 0).toFixed(2)} · GA ${(s.ga_avg ?? 0).toFixed(2)} · ${(s.pts_per_game ?? 0).toFixed(2)} pts/game</div></div>`;
}
async function openMatchDetail(m) {
  const q = new URLSearchParams({ league: m.league, date: m.date, home: m.home, away: m.away });
  const d = await api("/api/match-detail?" + q.toString());
  const h2h = d.head_to_head || {};
  const htTxt = d.home_ht_goals != null ? ` · Half-time ${d.home_ht_goals}–${d.away_ht_goals}` : "";
  $("matchDetail").innerHTML =
    `<div class="detail-score">${esc(m.home)} ${d.home_goals}–${d.away_goals} ${esc(m.away)}</div>` +
    `<div class="detail-sub">${esc(d.league)} · ${esc(d.date)}${esc(htTxt)}</div>` +
    `<div class="grid-2">${ctxHTML("🏠 " + m.home, d.home_ctx, "At home")}${ctxHTML("✈️ " + m.away, d.away_ctx, "Away")}</div>` +
    `<div class="muted" style="margin-top:14px">Head-to-head (all meetings in this league): ` +
    `${h2h.played ?? 0} played · ${h2h.home_team_wins ?? 0} home wins · ${h2h.draws ?? 0} draws · ${h2h.away_team_wins ?? 0} away wins · avg goals ${h2h.avg_goals != null ? h2h.avg_goals.toFixed(2) : "—"}</div>`;
  $("matchDetailCard").classList.remove("hidden");
  $("matchDetailCard").scrollIntoView({ behavior: "smooth", block: "start" });
}

/* ---------------- models ---------------- */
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
    $("modelConf").innerHTML = `<table><thead><tr><th></th><th class="num">Pred H</th><th class="num">Pred D</th><th class="num">Pred A</th></tr></thead><tbody>` +
      r.confusion_matrix.map((row, i) => `<tr><td>Actual ${["H", "D", "A"][i]}</td>` + row.map(v => `<td class="num">${v}</td>`).join("") + "</tr>").join("") +
      `</tbody></table><div class="muted" style="margin-top:8px">${r.note || ""}</div>`;
    $("modelResult").classList.remove("hidden");
    toast("Backtest complete");
  } catch (err) {
    $("modelResult").classList.remove("hidden"); $("modelCards").innerHTML = ""; setError($("modelConf"), err);
  } finally { clearLoading(btn); }
}

/* ---------------- command palette ---------------- */
const PALETTE_VIEWS = Object.entries(VIEW_TITLES).map(([key, [title]]) => ({ kind: "View", label: title, action: () => showView(key) }));
function paletteItems(q) {
  const s = (q || "").trim().toLowerCase();
  const views = PALETTE_VIEWS.filter(v => !s || v.label.toLowerCase().includes(s)).slice(0, 4);
  const teams = (META ? META.teams || [] : [])
    .filter(t => !s || t.toLowerCase().includes(s)).slice(0, 8)
    .map(t => ({ kind: "Team", label: t, action: () => selectTeamFromPalette(t) }));
  return [...views, ...teams];
}
function renderPalette() {
  const items = paletteItems($("paletteInput").value);
  $("paletteResults").innerHTML = items.length
    ? items.map((it, i) => `<button class="pal-item" data-i="${i}">${esc(it.label)}<span class="pal-kind">${esc(it.kind)}</span></button>`).join("")
    : '<div class="muted" style="padding:12px">No results</div>';
  $("paletteResults").dataset.items = JSON.stringify(items.map((_, i) => i));
  window._palItems = items;
}
async function selectTeamFromPalette(name) {
  closePalette();
  try {
    await openTeamProfile(name);
  } catch (e) { toast("Team not found: " + name, "err"); }
}
function openPalette() {
  $("palette").classList.remove("hidden");
  $("paletteInput").value = "";
  renderPalette();
  setTimeout(() => $("paletteInput").focus(), 30);
}
function closePalette() { $("palette").classList.add("hidden"); }

/* ---------------- all teams / monte carlo / players / sync ---------------- */
async function loadAllTeams() {
  const league = $("teamsLeague").value || null;
  const country = $("teamsCountry").value || null;
  const q = $("teamsSearch").value.trim() || null;
  const params = new URLSearchParams();
  if (league) params.set("league", league);
  if (country) params.set("country", country);
  if (q) params.set("q", q);
  try {
    const data = await api("/api/all-teams?" + params.toString());
    const teams = data.teams || [];
    if ($("teamsCountry").options.length <= 1 && teams.length) {
      const countries = [...new Set(teams.map(t => t.country).filter(Boolean))].sort();
      $("teamsCountry").innerHTML = '<option value="">All countries</option>' +
        countries.map(c => `<option>${c}</option>`).join("");
    }
    $("teamsCount").textContent = teams.length ? `${teams.length} teams` : "";
    $("teamsGrid").innerHTML = teams.length ? teams.map(t =>
      `<div class="team-card" data-team="${encodeURIComponent(t.name)}" data-league="${encodeURIComponent(t.league || "")}">
         ${avatar(t.name, "avatar-lg", t.crest_url)}
         <div class="tc-name">${esc(t.name)}</div>
         <div class="tc-meta">${esc(t.league || "—")}<br/>${esc(t.country || "—")} · ${t.played ?? 0} matches in data${t.stadium ? "<br/>🏟 " + esc(t.stadium) : ""}</div>
         <button class="btn-ghost follow-star ${isFollowing(t.name) ? "following" : ""}" data-follow-star="${esc(t.name)}" type="button">${isFollowing(t.name) ? "★ Following" : "☆ Follow"}</button>
       </div>`).join("")
      : '<div class="muted">No teams match these filters.</div>';
  } catch (err) { setError($("teamsGrid"), err); }
}

async function loadMonteCarlo() {
  const btn = $("mcBtn"); setLoading(btn, "Simulating…");
  try {
    const payload = await post("/api/montecarlo", {
      league: $("mcLeague").value, home: $("mcHome").value, away: $("mcAway").value,
      n: parseInt($("mcN").value, 10), seed: parseInt($("mcSeed").value || "42", 10),
    });
    $("mcTitle").textContent = `${payload.home} vs ${payload.away}`;
    const segs = renderDonut($("mcDonut"), payload.probs);
    $("mcLegend").innerHTML = segs.map(s =>
      `<div class="legend-row"><span class="legend-dot" style="background:${s.color}"></span>${s.label}<b>${pct(payload.probs[s.key])}</b></div>`).join("");
    const q = payload.total_goals_quantiles || {};
    $("mcChips").innerHTML =
      `<span class="chip">${payload.n.toLocaleString()} simulations</span>` +
      `<span class="chip">seed ${payload.seed}</span>` +
      `<span class="chip">λ ${payload.lambda_home.toFixed(2)} – ${payload.lambda_away.toFixed(2)}</span>` +
      `<span class="chip">Goals p10 ${q.p10} · median ${q.median} · p90 ${q.p90}</span>`;
    $("mcTop").innerHTML = (payload.top_scorelines || []).slice(0, 8).map(([h, a, pr], i) =>
      `<div class="score-row"><span class="rank">${i + 1}</span><span>${h} – ${a}</span><b>${pct(pr, 2)}</b></div>`).join("");
    const dist = payload.total_goals_distribution || {};
    $("mcTotals").innerHTML = Object.keys(dist).sort((a, b) => a - b)
      .map(k => barRow(`${k} goals`, dist[k], "pb-home", pct(dist[k]))).join("");
    animateBars($("mcTotals"));
    $("mcResult").classList.remove("hidden");
    toast(`Monte Carlo done: ${payload.n.toLocaleString()} simulations (seed ${payload.seed})`);
  } catch (err) {
    $("mcResult").classList.remove("hidden");
    setError($("mcTop"), err);
  } finally { clearLoading(btn); }
}

async function loadPlayers() {
  try {
    const data = await api("/api/players");
    $("playersStatus").textContent = data.note || "";
    if (data.available && data.players.length) {
      $("playersWrap").innerHTML = tableHTML(data.players, [
        { key: "name", label: "Player" }, { key: "team_name", label: "Team" },
        { key: "position", label: "Pos" }, { key: "nationality", label: "Nat" },
        { key: "age", label: "Age", num: true }, { key: "appearances", label: "App", num: true },
        { key: "goals", label: "Goals", num: true }, { key: "assists", label: "Assists", num: true },
        { key: "minutes_played", label: "Minutes", num: true },
      ]);
    } else {
      $("playersWrap").innerHTML = `<div class="muted">No player records in the local database yet. Player statistics appear here automatically only when a licensed player-data provider supplies them — they are never invented.</div>`;
    }
  } catch (err) { setError($("playersStatus"), err); }
}

async function loadSync() {
  try {
    const s = await api("/api/sync/status");
    $("providerCards").innerHTML = (s.providers || []).map(p =>
      `<div class="prov-card"><span class="prov-dot ${p.available ? "prov-ok" : "prov-off"}"></span>
       <div><div style="font-weight:700">${esc(p.name)}</div>
       <div class="muted">${esc(p.detail)}</div>
       <div class="muted">${(p.capabilities || []).map(c => `<span class="chip" style="margin:4px 4px 0 0;padding:3px 10px">${c}</span>`).join("")}</div></div></div>`).join("");
    const ls = s.last_sync;
    $("syncLastInfo").textContent = ls
      ? `Last sync: ${ls.source} · ${ls.status} · ${ls.finished_at || ls.started_at}`
      : "No sync run yet this session/database.";
    $("syncCoverage").innerHTML = (s.coverage && s.coverage.length)
      ? tableHTML(s.coverage, [
          { key: "name", label: "Competition" }, { key: "country", label: "Country" },
          { key: "matches", label: "Matches", num: true }, { key: "teams", label: "Teams", num: true },
          { key: "has_logo", label: "Logo", fmt: (v) => v ? "✓" : "—" },
        ])
      : '<div class="muted">No coverage data.</div>';
  } catch (err) { setError($("providerCards"), err); }
}

/* ---------------- crypto support ---------------- */
async function loadCrypto() {
  try {
    const cfg = await api("/api/crypto/config");
    const coins = Object.entries(cfg.coins || {});
    if (!coins.length) {
      $("cryptoCoins").innerHTML = `<div class="muted">Crypto donations are not configured on this deployment yet.<br/>
        Owner: set <code>CRYPTO_BTC_ADDRESS</code> / <code>CRYPTO_ETH_ADDRESS</code> / <code>CRYPTO_USDT_ADDRESS</code> /
        <code>CRYPTO_LTC_ADDRESS</code> in the host's secret settings (see MONETIZATION.md), then reload.<br/>
        Crypto invoices: ${cfg.invoice_configured ? "available below ✓" : "configure NOWPAYMENTS_API_KEY first"}.</div>`;
      return;
    }
    $("cryptoCoins").innerHTML = `<div class="team-grid">` + coins.map(([code, c]) =>
      `<div class="team-card" style="cursor:default">
         <img src="/api/crypto/qr/${code}" alt="${c.label} QR code" style="width:124px;height:124px;border-radius:14px;background:#fff;padding:8px"/>
         <div class="tc-name">${esc(c.label)}</div>
         <div class="tc-meta">${esc(c.network)}<br/><code style="word-break:break-all">${esc(c.address)}</code></div>
         <button class="btn-primary copy-btn" style="margin-top:10px;padding:8px 16px;font-size:12.5px" data-addr="${esc(c.address)}">Copy address</button>
       </div>`).join("") + `</div>
       <div class="muted" style="margin-top:10px">Send only the matching network asset (e.g. USDT-TRC20 addresses start with T). Verify before confirming — crypto transfers cannot be reversed.</div>`;
    document.querySelectorAll(".copy-btn").forEach(b => b.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(b.dataset.addr); toast("Address copied"); }
      catch (e) { toast("Copy failed — select the address text manually", "err"); }
    }));
  } catch (e) { setError($("cryptoCoins"), e); }
}

/* ---------------- following (favourites, browser-local) ---------------- */
const FOLLOW_KEY = "fi_following_teams";
function loadFollowed() {
  try { const v = JSON.parse(localStorage.getItem(FOLLOW_KEY) || "[]"); return Array.isArray(v) ? v.filter(x => typeof x === "string" && x.trim()) : []; }
  catch (e) { return []; }
}
function saveFollowed(list) { try { localStorage.setItem(FOLLOW_KEY, JSON.stringify(list)); } catch (e) { /* private mode */ } }
function isFollowing(team) { return loadFollowed().includes(team); }
function toggleFollow(team) {
  const list = loadFollowed();
  const next = list.includes(team) ? list.filter(t => t !== team) : [...list, team];
  saveFollowed(next);
  toast(next.includes(team) ? "Following " + team : "Removed " + team + " from Following");
  syncFollowButtons();
  renderFollowing().catch(console.error);
  return next.includes(team);
}
function syncFollowButtons() {
  document.querySelectorAll("[data-follow-star]").forEach(b => {
    const on = isFollowing(b.dataset.followStar);
    b.textContent = on ? "\u2605 Following" : "\u2606 Follow";
    b.classList.toggle("following", on);
  });
  const team = $("teamSelect") ? $("teamSelect").value : "";
  const btn = $("teamFollowBtn");
  if (btn && team) {
    const on = isFollowing(team);
    btn.textContent = on ? "\u2605 Following" : "\u2606 Follow";
    btn.classList.toggle("following", on);
  }
}
async function promptFollowTeam() {
  const picked = (META && META.teams && META.teams[0]) ? META.teams[0] : "";
  const name = prompt("Type a team name to follow (e.g. Arsenal FC):", picked);
  if (!name || !name.trim()) return;
  const trimmed = name.trim();
  const hit = ((META && META.teams) || []).find(t => t.toLowerCase() === trimmed.toLowerCase());
  if (!hit) { toast("Team not found in database: " + trimmed, "err"); return; }
  if (isFollowing(hit)) { toast(hit + " is already followed"); return; }
  toggleFollow(hit);
}
async function followCardHTML(team) {
  const crest = crestOf(team);
  let latest = '<span class="muted">no matches yet</span>';
  let next = '<span class="muted">no upcoming fixture in data</span>';
  try {
    const done = await api("/api/match-center?league=All&status=completed&limit=400");
    const mine = (done.matches || []).filter(m => m.home === team || m.away === team);
    if (mine.length) {
      const m = mine[0];
      latest = "<b>" + esc(m.score) + "</b> <span class=\"muted\">" + esc(m.home) + " vs " + esc(m.away) + " \u00b7 " + esc(m.date) + "</span>";
    }
  } catch (e) { /* keep fallbacks */ }
  try {
    const up = await api("/api/match-center?league=All&status=upcoming&limit=400");
    const mine = (up.matches || []).filter(m => m.home === team || m.away === team);
    if (mine.length) {
      const m = mine[mine.length - 1];
      next = '<span class="muted">Next:</span> ' + esc(m.home) + " vs " + esc(m.away) + " \u00b7 " + esc(m.date);
    }
  } catch (e) { /* keep fallbacks */ }
  return '<div class="follow-row" data-follow-team="' + esc(team) + '" title="Open profile">' + avatar(team, "", crest)
    + '<span><b>' + esc(team) + '</b><br/><span class="muted">Last: ' + latest + '</span><br/>' + next + '</span>'
    + '<button class="follow-next" data-unfollow="' + esc(team) + '" aria-label="Unfollow ' + esc(team) + '">\u00d7</button></div>';
}
async function renderFollowing() {
  const list = loadFollowed();
  const targets = [$("followingWrap"), $("followingWrapFull")].filter(Boolean);
  if (!list.length) {
    const empty = '<div class="muted">No teams followed yet. Use <b>+ Follow a team</b>, or star a team from its profile.</div>';
    targets.forEach(el => { el.innerHTML = empty; });
    return;
  }
  const cards = [];
  for (const team of list) cards.push(await followCardHTML(team));
  const html = cards.join("");
  targets.forEach(el => { el.innerHTML = html; });
}
async function loadNews() {
  const btn = $("newsRefreshBtn");
  if (btn) setLoading(btn, "Loading…");
  try {
    const d = await api("/api/news?limit=30");
    const items = d.items || [];
    $("newsMeta").textContent = (d.sources || []).join(" · ") + " · " + (d.fetched_at || "").replace("T", " ").slice(0, 16) + " UTC";
    $("newsWrap").innerHTML = items.length ? items.map(n =>
      '<a class="news-item" href="' + esc(n.link) + '" target="_blank" rel="noopener noreferrer">'
      + '<div class="news-title">' + esc(n.title) + '</div>'
      + (n.description ? '<div class="news-desc">' + esc(n.description) + '</div>' : "")
      + '<div class="news-meta"><span class="news-src">' + esc(n.source) + '</span><span>' + esc((n.published || "").replace("T", " ").slice(0, 16)) + '</span><span style="margin-left:auto">Read article ↗</span></div></a>'
    ).join("") : '<div class="muted">No news right now. Try again shortly.</div>';
  } catch (e) { setError($("newsWrap"), e); }
  finally { if (btn) clearLoading(btn); }
}

/* ---------------- init ---------------- */
async function init() {
  renderSponsors();
  document.querySelectorAll("[data-goto]").forEach(b =>
    b.addEventListener("click", () => showView(b.dataset.goto)));
  try {
    META = await api("/api/meta");
  } catch (e) {
    document.body.insertAdjacentHTML("afterbegin", `<div class="error-box" style="margin:16px">Cannot reach API: ${e.message}. Is api_server.py running?</div>`);
    return;
  }
  $("dbPill").textContent = `● ${META.matches.toLocaleString()} matches`;
  $("chipMatches").textContent = `${META.matches.toLocaleString()} matches`;
  $("chipLeagues").textContent = `${META.leagues.length} leagues`;
  $("statMatches").textContent = META.matches.toLocaleString();
  const _dsM = $("dsMatches"); if (_dsM) _dsM.textContent = META.matches.toLocaleString();
  const _dsN = $("dsMatchesNote"); if (_dsN) _dsN.textContent = `${META.leagues.length} European competitions · ${META.teams.length} clubs tracked`;
  $("statReal").textContent = META.real_matches.toLocaleString();
  $("statLeagues").textContent = META.leagues.length;
  $("statTeams").textContent = META.teams.length;
  $("statHeroNote").textContent = `${META.leagues.length} European competitions · ${META.teams.length} clubs tracked`;

  document.querySelectorAll(".league-select").forEach(sel => fillLeagues(sel));
  $("teamsLeague").insertAdjacentHTML("afterbegin", '<option value="">All leagues</option>');
  $("teamsLeague").value = "";

  wireCascade($("dashLeague"), [[$("dashTeam"), true]], () => loadDashboard().catch(console.error));
  wireCascade($("predLeague"), [[$("predHome"), false], [$("predAway"), false]]);
  wireCascade($("teamLeague"), [[$("teamSelect"), false]]);
  wireCascade($("leagueViewSelect"), [], () => loadLeagueView().catch(console.error));
  wireCascade($("matchesLeague"), [[$("matchesTeam"), false]], () => loadMatches().catch(console.error));
  wireCascade($("scoreLeague"), [[$("scoreHome"), false], [$("scoreAway"), false]]);
  wireCascade($("goalsLeague"), [[$("goalsHome"), false], [$("goalsAway"), false]]);
  wireCascade($("modelLeague"), []);
  wireCascade($("mcLeague"), [[$("mcHome"), false], [$("mcAway"), false]]);
  wireCascade($("teamsLeague"), [], () => loadAllTeams().catch(console.error));

  for (const sel of document.querySelectorAll(".league-select")) {
    sel.dispatchEvent(new Event("change"));
  }
  await loadDashboard().catch(console.error);
  await loadLeagueView().catch(console.error);

  const counts = Object.entries(META.counts).sort((a, b) => b[1] - a[1]);
  const maxC = counts.length ? counts[0][1] : 1;
  $("dataCounts").innerHTML = counts.length
    ? counts.map(([k, v]) =>
        `<div class="score-row"><span>${esc(k)}</span><span class="pb-track" style="max-width:280px"><span class="pb-fill pb-home" style="display:block;width:${Math.round(v / maxC * 100)}%"></span></span><b>${v.toLocaleString()}</b></div>`).join("")
    : '<div class="muted">No data yet.</div>';

  document.querySelectorAll(".nav-item").forEach(b =>
    b.addEventListener("click", () => showView(b.dataset.view)));

  $("predBtn").addEventListener("click", () => {
    const oh = parseFloat($("oddsHome").value), ox = parseFloat($("oddsDraw").value), oa = parseFloat($("oddsAway").value);
    const odds = (oh > 1 && ox > 1 && oa > 1) ? { home: oh, draw: ox, away: oa } : undefined;
    return runPredict($("predLeague"), $("predHome"), $("predAway"), $("predBtn"), (p) =>
      renderPredictInto(p, {
        wrap: $("predResult"), title: $("predTitle"), donut: $("donutWrap"), legend: $("probLegend"),
        reliability: $("predReliability"), chips: $("predChips"),
        factors: $("predFactors"), markets: $("predMarkets"), topScores: $("predTopScores"),
        odds: $("predOdds"), h2h: $("predH2H"), mc: $("predMC"), dl: $("predDl"), briefing: $("predBriefing"),
      }), odds ? { odds } : {}).catch(() => {});
  });

  $("teamBtn").addEventListener("click", loadTeam);
  $("teamFollowBtn")?.addEventListener("click", () => { const t = $("teamSelect").value; if (t) toggleFollow(t); });
  $("teamSelect")?.addEventListener("change", syncFollowButtons);
  $("followAddBtn")?.addEventListener("click", promptFollowTeam);
  document.addEventListener("click", (e) => {
    const star = e.target.closest("[data-follow-star]");
    if (star) { e.stopPropagation(); toggleFollow(star.dataset.followStar); return; }
    const unf = e.target.closest("[data-unfollow]");
    if (unf) { e.stopPropagation(); toggleFollow(unf.dataset.unfollow); return; }
    const row = e.target.closest("[data-follow-team]");
    if (row) openTeamProfile(row.dataset.followTeam).catch(err => toast(err.message || "Team not found", "err"));
  });
  $("predDl").addEventListener("click", downloadPredictionCsv);
  $("leagueSeason").addEventListener("change", () => loadLeagueView().catch(console.error));
  $("leagueAsOf").addEventListener("change", () => loadLeagueView().catch(console.error));
  $("liveBtn").addEventListener("click", () => {
    LIVE_MODE = !LIVE_MODE;
    $("liveBtn").textContent = LIVE_MODE ? "● Live — tap for local data" : "🔴 Live standings";
    loadLeagueView().catch(console.error);
  });
  loadInsights().catch(console.error);
  loadDashboardSlider().catch(console.error);
  loadCompStrip().catch(console.error);
  syncFollowButtons();

  $("scoreBtn").addEventListener("click", () =>
    runPredict($("scoreLeague"), $("scoreHome"), $("scoreAway"), $("scoreBtn"), (p) => {
      $("scoreTitle").textContent = `${p.home} vs ${p.away}`;
      renderHeatmap($("heatmapWrap"), p.matrix, p.home, p.away);
      $("scoreList").innerHTML = (p.top_scores || []).slice(0, 10).map(([h, a, pr], i) =>
        `<div class="score-row"><span class="rank">${i + 1}</span><span>${h} – ${a}</span><b>${pct(pr, 2)}</b></div>`).join("");
      $("scoreResult").classList.remove("hidden");
    }).catch(() => {}));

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
        barRow(`${t} goals`, totals[t], "pb-home", pct(totals[t]))
      ).join("");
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

  $("matchesBtn").addEventListener("click", loadMatches);
  $("matchesSearch").addEventListener("input", (e) => renderMatches(e.target.value));
  $("matchesWrap").addEventListener("click", (e) => {
    const card = e.target.closest(".match-card");
    if (!card) return;
    const m = MATCHES_CACHE[+card.dataset.idx];
    if (!m) return;
    if (e.target.closest(".predict-mini")) {
      goPredict(m.league, m.home, m.away).catch(err => toast(err.message || "Predict failed", "err"));
      return;
    }
    if (m.status === "upcoming") {
      $("matchDetail").innerHTML =
        `<div class="detail-score">${esc(m.home)} vs ${esc(m.away)}</div>` +
        `<div class="detail-sub">${esc(m.league)} · ${esc(m.date)} · upcoming fixture (no score yet)</div>` +
        `<div class="muted" style="text-align:center">Use the Predict button on the card to run the model on this fixture.</div>`;
      $("matchDetailCard").classList.remove("hidden");
      $("matchDetailCard").scrollIntoView({ behavior: "smooth" });
      return;
    }
    openMatchDetail(m).catch(err => setError($("matchDetail"), err));
  });
  document.querySelectorAll("#matchStatusSeg .seg-btn").forEach(b =>
    b.addEventListener("click", () => {
      document.querySelectorAll("#matchStatusSeg .seg-btn").forEach(x => x.classList.remove("active"));
      b.classList.add("active");
      MATCH_STATUS = b.dataset.status;
      loadMatches().catch(console.error);
    }));

  // all teams
  $("teamsBtn").addEventListener("click", loadAllTeams);
  $("teamsCountry").addEventListener("change", loadAllTeams);
  $("teamsSearch").addEventListener("input", loadAllTeams);
  $("teamsGrid").addEventListener("click", (e) => {
    const card = e.target.closest(".team-card");
    if (!card) return;
    const name = decodeURIComponent(card.dataset.team);
    const league = decodeURIComponent(card.dataset.league || "");
    openTeamProfile(name, league || undefined).catch(err => toast(err.message || "Team not found", "err"));
  });

  // monte carlo
  $("mcBtn").addEventListener("click", loadMonteCarlo);

  // sync button
  $("syncBtn").addEventListener("click", async () => {
    const btn = $("syncBtn"); setLoading(btn, "Syncing…");
    try {
      const r = await post("/api/sync", { source: $("syncSource").value, competition: $("syncComp").value || "ucl" });
      toast("Sync finished: " + r.source);
      await loadSync();
    } catch (err) { toast(err.message || "Sync failed", "err"); }
    finally { clearLoading(btn); }
  });

  $("modelBtn").addEventListener("click", loadModels);

  // initial loads for expansion views
  loadPlayers().catch(console.error);
  loadCrypto().catch(console.error);
  loadNews().catch(console.error);
  $("newsRefreshBtn")?.addEventListener("click", () => loadNews().catch(console.error));
  $("invoiceBtn").addEventListener("click", async () => {
    const btn = $("invoiceBtn"); setLoading(btn, "Creating invoice…");
    try {
      const r = await post("/api/payments/crypto-invoice", {
        amount_usd: parseFloat($("invoiceAmount").value),
        description: $("invoiceDesc").value,
      });
      window.open(r.invoice_url, "_blank");
      toast("Invoice created — complete payment in the new tab");
    } catch (e) { toast(e.message || "Invoice failed", "err"); }
    finally { clearLoading(btn); }
  });
  loadSync().catch(console.error);
  try {
    const comps = await api("/api/competitions");
    const apiComps = (comps.competitions || []).filter(c => c.api_code);
    $("syncComp").innerHTML = apiComps.map(c => `<option value="${esc(c.key)}">${esc(c.name)}</option>`).join("");
  } catch (e) { /* syncComp stays empty; API fetch needs key anyway */ }

  // command palette
  $("paletteBtn").addEventListener("click", openPalette);
  $("paletteInput").addEventListener("input", renderPalette);
  $("paletteInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      const first = (window._palItems || [])[0];
      if (first) first.action();
    }
  });
  $("paletteResults").addEventListener("click", (e) => {
    const btn = e.target.closest(".pal-item");
    if (!btn) return;
    const item = (window._palItems || [])[+btn.dataset.i];
    if (item) item.action();
  });
  $("palette").addEventListener("click", (e) => { if (e.target === $("palette")) closePalette(); });
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openPalette(); }
    if (e.key === "Escape") closePalette();
  });

  window.addEventListener("resize", () => {
    if ($("view-dashboard").classList.contains("active")) loadDashboard().catch(() => {});
  });
}

init();
