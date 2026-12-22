"""Premium web app — FastAPI backend for the custom frontend (frontend/).

Serves the hand-built premium UI at / and a small JSON API that reuses the
exact same prediction engine as the Streamlit app (single source of truth).

Run:  python api_server.py          # http://127.0.0.1:8600
      PORT=9000 python api_server.py
"""
from __future__ import annotations

import os
import sys
import threading
import time
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except Exception:
    pass

import numpy as np  # noqa: E402
from fastapi import Depends, FastAPI, Header, HTTPException  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel  # noqa: E402

app = FastAPI(title="Football Intelligence API")


class RateLimiter:
    """Simple per-key sliding-window limiter (in-memory, thread-safe)."""

    def __init__(self, limits: dict[str, tuple[int, float]]):
        self.limits = limits
        self._hits: dict[str, deque] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, bucket: str, now: float | None = None) -> bool:
        limit, window = self.limits[bucket]
        ts = time.monotonic() if now is None else now
        with self._lock:
            dq = self._hits.setdefault(key, deque())
            while dq and ts - dq[0] >= window:
                dq.popleft()
            if len(dq) >= limit:
                return False
            dq.append(ts)
            return True


# general API traffic vs expensive compute (monte-carlo/backtest/sync/payments)
rate_limiter = RateLimiter({"general": (120, 60.0), "expensive": (15, 60.0), "crest": (600, 60.0)})
EXPENSIVE_PREFIXES = ("/api/montecarlo", "/api/backtest", "/api/sync", "/api/payments")


CREST_ALLOWED_HOSTS = {
    "a.espncdn.com",
    "thumb.wikimedia.org",
    "upload.wikimedia.org",
}
CREST_PROXY_CACHE: dict[str, tuple[float, bytes, str]] = {}
CREST_PROXY_TTL_SECONDS = 60 * 60 * 24 * 7
CREST_PROXY_LOCK = threading.Lock()


def _crest_proxy_url(url: str | None) -> str | None:
    """Route external crests through the same-origin cache endpoint.

    Local/static logo URLs are unchanged. Other remote URL schemes/hosts are
    rejected by returning None, forcing the monogram fallback."""
    if not url:
        return None
    from urllib.parse import quote, urlparse
    raw = str(url).strip()
    if raw.startswith("/static/"):
        return raw
    parsed = urlparse(raw)
    if parsed.scheme != "https" or parsed.hostname not in CREST_ALLOWED_HOSTS:
        return None
    return "/api/crest?url=" + quote(raw, safe="")


@app.middleware("http")
async def security_headers(request, call_next):
    if request.url.path.startswith("/api/"):
        from fastapi.responses import JSONResponse
        if request.url.path == "/api/crest":
            bucket = "crest"
        elif request.url.path.startswith(EXPENSIVE_PREFIXES):
            bucket = "expensive"
        else:
            bucket = "general"
        client_ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "unknown")
        if not rate_limiter.allow(f"{bucket}:{client_ip}", bucket):
            return JSONResponse(status_code=429,
                                content={"detail": "Too many requests — please slow down and retry shortly."},
                                headers={"Retry-After": "60"})
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' https: data:; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; script-src 'self'; "
        "connect-src 'self'; frame-ancestors 'none'")
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    if proto == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


def require_token(x_api_token: str | None = Header(default=None)) -> None:
    """Optional shared-secret guard for expensive/mutating endpoints.

    Active only when API_TOKEN env var is set on the host (recommended for
    any public deployment). Locally (unset) the app stays open for ease.
    """
    expected = os.environ.get("API_TOKEN", "")
    if expected and x_api_token != expected:
        raise HTTPException(status_code=401, detail="Missing or invalid API token")


# --------------------------------------------------------------------------
# data access (fresh read per request; SQLite is tiny)
# --------------------------------------------------------------------------
def load_df():
    from database.db import init_db, load_matches
    init_db()
    df = load_matches()
    if df is None or len(df) == 0:
        demo_path = ROOT / "data" / "raw" / "sample_synthetic_matches.csv"
        if demo_path.exists():
            from data_collection.csv_importer import import_csv
            from data_collection.preprocessing import clean_matches
            from database.db import insert_matches
            insert_matches(clean_matches(import_csv(str(demo_path))))
            df = load_matches()
    return df


def league_subset(df, league: str | None):
    if league and league != "All" and len(df) and "league" in df.columns:
        sub = df[df["league"].astype(str) == league]
        if len(sub):
            return sub
    return df


def team_names(df) -> list[str]:
    if df is None or len(df) == 0:
        return []
    return sorted(set(df["home_team"].astype(str)) | set(df["away_team"].astype(str)))


# --------------------------------------------------------------------------
# payload builders (pure, unit-testable without HTTP)
# --------------------------------------------------------------------------
def crest_map() -> dict:
    """team name -> browser-safe crest URL.

    External provider crests are routed through /api/crest (same-origin
    cache, 7 days) so browser requests are not exposed to burst 429s from
    Wikimedia/ESPN. Local /static/ URLs stay direct; unsafe or unknown
    hosts are omitted and the UI uses its monogram fallback."""
    try:
        from database.db import team_crest_map
        return {name: proxied for name, url in team_crest_map().items()
                if (proxied := _crest_proxy_url(url))}
    except Exception:
        return {}


CALENDAR_LEAGUES = {"Eliteserien", "Allsvenskan"}


def _season_window(sub, league: str, season: str | None = None):
    """Season subset + label. With `season` (e.g. '2025-26') the window is
    Aug->Aug (Jan->Jan for calendar leagues); without it, latest season."""
    if season:
        try:
            y = int(str(season)[:4])
        except ValueError:
            y = None
        if y is not None and len(sub):
            if league in CALENDAR_LEAGUES:
                cand = sub[(sub["date"] >= pd.Timestamp(y, 1, 1)) & (sub["date"] < pd.Timestamp(y + 1, 1, 1))]
            else:
                cand = sub[(sub["date"] >= pd.Timestamp(y, 8, 1)) & (sub["date"] < pd.Timestamp(y + 1, 8, 1))]
            if len(cand):
                return cand, f"season {season}"
            return sub.iloc[0:0], f"season {season} (no matches in data)"
    season_sub, season_label = sub, "all imported seasons"
    if len(sub) >= 20:
        maxd = pd.Timestamp(sub["date"].max())
        if league in {"Eliteserien", "Allsvenskan"}:
            cand = sub[sub["date"] >= pd.Timestamp(maxd.year, 1, 1)]
            if len(cand) >= 20:
                return cand, f"latest season (from {maxd.year}-01-01)"
        start_year = maxd.year if maxd.month >= 8 else maxd.year - 1
        cand = sub[sub["date"] >= pd.Timestamp(start_year, 8, 1)]
        if len(cand) >= 20:
            return cand, f"latest season (from {start_year}-08-01)"
        if len(cand) > 0:
            cand365 = sub[sub["date"] >= maxd - pd.Timedelta(days=365)]
            if len(cand365) > len(cand):
                return cand365, "last 12 months of imported data"
    return season_sub, season_label


def build_meta(df) -> dict:
    counts = {}
    if len(df) and "league" in df.columns:
        counts = {str(k): int(v) for k, v in df["league"].value_counts().items()}
    return {
        "matches": int(len(df)),
        "leagues": sorted(counts),
        "counts": counts,
        "teams": team_names(df),
        "team_crests": crest_map(),
        "real_matches": int((~df["is_synthetic"]).sum()) if len(df) and "is_synthetic" in df.columns else int(len(df)),
    }


def build_predict(df, league: str, home: str, away: str, odds: dict | None = None) -> dict:
    from analysis.odds_analysis import analyse_odds
    from prediction.match_predictor import MatchPredictor
    sub = league_subset(df, league)
    teams = team_names(sub)
    if home not in teams or away not in teams:
        raise ValueError(f"Teams not found in league '{league}': {home} / {away}")
    result = MatchPredictor(sub).predict(home, away, odds=odds)
    from analysis.form_analysis import head_to_head as _h2h
    from analysis.form_analysis import recent_form as _rf
    from analysis.narrative import generate_briefing
    from models.monte_carlo import simulate as _simulate
    _mc = _simulate(result["lambda_home"], result["lambda_away"], n=10_000, seed=42)
    mk = result["markets"]
    _fh, _fa = _rf(sub, home, 5), _rf(sub, away, 5)
    try:
        from analysis.advanced import team_momentum as _tm
        _mom_h, _mom_a = _tm(sub, home), _tm(sub, away)
    except Exception:
        _mom_h = _mom_a = None
    _h2h_data = _h2h(sub, home, away)
    _ctx = _match_context(sub, home, away)
    _briefing = generate_briefing(
        home, away, form_home=_fh, form_away=_fa, momentum_home=_mom_h, momentum_away=_mom_a,
        h2h=_h2h_data, probs=result["ensemble"]["probabilities"],
        lambda_home=result["lambda_home"], lambda_away=result["lambda_away"],
        over_25=mk["over"][2.5], btts_yes=mk["btts_yes"],
        top_score=mk["top_scores"][0] if mk["top_scores"] else None,
        reliability_level=result["reliability"].get("level", ""),
        rest_home=_ctx.get("rest_days_home"), rest_away=_ctx.get("rest_days_away"))
    matrix = result["score_matrix"][:7, :7].round(5).tolist()
    return {
        "home": home, "away": away, "league": league,
        "probs": result["ensemble"]["probabilities"],
        "lambda_home": result["lambda_home"], "lambda_away": result["lambda_away"],
        "n_prior_home": result["n_home_prior"], "n_prior_away": result["n_away_prior"],
        "over": {str(k): v for k, v in mk["over"].items()},
        "under": {str(k): v for k, v in mk["under"].items()},
        "btts_yes": mk["btts_yes"], "btts_no": mk["btts_no"],
        "top_scores": [[h, a, p] for h, a, p in mk["top_scores"]],
        "correct_score": mk["correct_score"],
        "matrix": matrix,
        "reliability": result["reliability"],
        "elo_diff": result["elo_diff_adj"],
        "factors": result["factors"],
        "half_time": result["half_time"],
        "odds_analysis": result.get("odds_analysis") or (analyse_odds(result["ensemble"]["probabilities"], odds) if odds else None),
        "context": _match_context(sub, home, away),
        "form_home": _fh, "form_away": _fa,
        "briefing": _briefing,
        "momentum_home": (_mom_h or {}).get("index"), "momentum_away": (_mom_a or {}).get("index"),
        "montecarlo_quick": {"n": _mc["n"], "seed": _mc["seed"], "probs": _mc["probs"],
                             "top_scorelines": _mc["top_scorelines"][:3]},
    }


def _match_context(sub, home: str, away: str) -> dict:
    """Rest days + congestion from the actual fixture list (reference =
    latest match date in this league subset). Injuries/weather are not in
    the data and are therefore reported as unavailable, never assumed."""
    from analysis.form_analysis import rest_days, schedule_congestion
    if sub is None or len(sub) == 0:
        return {"available": False}
    ref = sub["date"].max()
    return {
        "available": True, "reference_date": str(pd.Timestamp(ref).date()),
        "rest_days_home": rest_days(sub, home, ref), "rest_days_away": rest_days(sub, away, ref),
        "matches_last_14d_home": schedule_congestion(sub, home, ref),
        "matches_last_14d_away": schedule_congestion(sub, away, ref),
        "injuries": None, "weather": None,
        "note": "Rest/congestion computed from imported fixtures; injuries/weather not in data (not used).",
    }


def build_team(df, league: str, team: str) -> dict:
    from analysis.form_analysis import head_to_head  # noqa: F401 (kept for parity w/ Streamlit)
    from analysis.team_analysis import team_summary
    from models.elo import EloSystem
    sub = league_subset(df, league)
    if team not in team_names(sub):
        raise ValueError(f"Team not found in league '{league}': {team}")
    summary = team_summary(sub, team, elo=EloSystem().fit(sub))
    series = sub[(sub["home_team"] == team) | (sub["away_team"] == team)].sort_values("date").tail(24)
    gf, ga, dates = [], [], []
    for _, r in series.iterrows():
        if r["home_team"] == team:
            gf.append(int(r["home_goals"])); ga.append(int(r["away_goals"]))
        else:
            gf.append(int(r["away_goals"])); ga.append(int(r["home_goals"]))
        dates.append(str(pd.Timestamp(r["date"]).date()))
    summary["series"] = {"dates": dates, "goals_for": gf, "goals_against": ga}
    summary["league"] = league
    recent = []
    _crests = crest_map()
    _full_team = sub[(sub["home_team"] == team) | (sub["away_team"] == team)].sort_values("date")
    for _, r in _full_team.iterrows():
        is_home = str(r["home_team"]) == team
        gf_r = int(r["home_goals"] if is_home else r["away_goals"])
        ga_r = int(r["away_goals"] if is_home else r["home_goals"])
        _opp = str(r["away_team"] if is_home else r["home_team"])
        recent.append({
            "date": str(pd.Timestamp(r["date"]).date()),
            "opponent": _opp, "opponent_crest": _crests.get(_opp),
            "venue": "H" if is_home else "A",
            "score": f"{gf_r}–{ga_r}",
            "result": "W" if gf_r > ga_r else ("D" if gf_r == ga_r else "L"),
        })
    summary["recent_results"] = list(reversed(recent))
    # registry info (provider crest/colors/stadium when available)
    from database.db import load_teams as _load_teams
    reg = {}
    try:
        tdf = _load_teams()
        hit = tdf[tdf["name"].astype(str) == team]
        if len(hit):
            reg = hit.iloc[0].to_dict()
    except Exception:
        reg = {}
    for field_name in ["crest_url", "country", "stadium", "website", "primary_color", "secondary_color", "short_name"]:
        summary[field_name] = reg.get(field_name) if reg.get(field_name) not in (None, "") else None
    if not summary.get("country"):
        from data_collection.european_leagues import COMPETITIONS as _COMPS
        for _e in _COMPS.values():
            if _e["name"] == league:
                summary["country"] = _e["country"]
                break
    # latest-season position / points / W-D-L-GF-GA-GD
    from analysis.league_analysis import league_table as _lt
    season_sub, season_label = _season_window(sub, league)
    stab = _lt(season_sub).reset_index(drop=True)
    pos_row = stab[stab["team"].astype(str) == team]
    if len(pos_row):
        r = pos_row.iloc[0]
        summary["position"] = int(pos_row.index[0]) + 1
        summary["points"] = int(r["Pts"])
        summary["season_stats"] = {k: int(r[k]) for k in ["P", "W", "D", "L", "GF", "GA", "GD"]}
        summary["season_label"] = season_label
    # advanced analysis (momentum / defence / attack)
    from analysis.advanced import attacking_analysis, defensive_analysis, team_momentum
    summary["momentum"] = team_momentum(sub, team)
    summary["defence"] = defensive_analysis(sub, team)
    summary["attack"] = attacking_analysis(sub, team)
    return summary


def _comp_logo_map() -> dict:
    try:
        from database.db import load_competitions
        cdf = load_competitions()
        return {str(r["name"]): proxied for _, r in cdf.iterrows()
                if r.get("logo_url") not in (None, "")
                and (proxied := _crest_proxy_url(r["logo_url"]))}
    except Exception:
        return {}


def build_league(df, league: str, season: str | None = None, as_of: str | None = None) -> dict:
    from analysis.form_analysis import recent_form
    from analysis.league_analysis import league_summary, league_table
    sub = league_subset(df, league)
    if as_of:
        sub = sub[sub["date"] <= pd.Timestamp(as_of)]
    # Standings = requested/latest season in the data; summary covers all seasons.
    season_sub, season_label = _season_window(sub, league, season)
    table = league_table(season_sub).to_dict(orient="records")
    crests = crest_map()
    for row in table:  # last-5 form + provider crest per team
        row["form5"] = recent_form(sub, str(row["team"]), 5).get("form", "")
        row["crest_url"] = crests.get(str(row["team"]))
    return {
        "league": league,
        "season": season_label,
        "season_matches": int(len(season_sub)),
        "logo_url": _comp_logo_map().get(league),
        "summary": league_summary(sub),
        "table": table,
        "recent": sub.sort_values("date").tail(15)[["date", "home_team", "away_team", "home_goals", "away_goals"]]
        .assign(date=lambda d: d["date"].astype(str)).to_dict(orient="records") if len(sub) else [],
    }


def build_backtest(df, league: str, step: int = 5) -> dict:
    """Sampled expanding-window backtest (every `step`-th match) to keep the
    request fast on big leagues; standard metrics via evaluation.metrics."""
    import numpy as np
    from evaluation import metrics
    from models.strength import estimate_lambdas
    from prediction.probability_engine import markets_from_matrix
    from prediction.score_matrix import build_score_matrix

    sub = league_subset(df, league).sort_values("date").reset_index(drop=True)
    ys, probs = [], []
    min_train = 30
    for i in range(min_train, len(sub), step):
        row = sub.iloc[i]
        est = estimate_lambdas(sub.iloc[:i], str(row["home_team"]), str(row["away_team"]),
                               reference=row["date"])
        mk = markets_from_matrix(build_score_matrix(est["lambda_home"], est["lambda_away"],
                                                    method="dixon_coles"))
        y = 0 if row["home_goals"] > row["away_goals"] else (2 if row["away_goals"] > row["home_goals"] else 1)
        ys.append(y)
        probs.append([mk["home_win"], mk["draw"], mk["away_win"]])
    if not ys:
        return {"n": 0, "message": "insufficient history for backtest"}
    ys = np.array(ys); probs = np.array(probs)
    return {
        "n": int(len(ys)), "step": step, "league": league,
        "accuracy": metrics.accuracy(ys, probs),
        "log_loss": metrics.log_loss(ys, probs),
        "brier": metrics.brier_score(ys, probs),
        "rps": metrics.ranked_probability_score(ys, probs),
        "confusion_matrix": metrics.confusion_matrix(ys, probs).tolist(),
        "note": f"Chronological expanding-window Dixon-Coles, every {step}th match sampled.",
    }


def build_matches(df, league: str = "All", team: str | None = None,
                  limit: int = 100, offset: int = 0) -> dict:
    sub = league_subset(df, league)
    if team:
        sub = sub[(sub["home_team"].astype(str) == team) | (sub["away_team"].astype(str) == team)]
    total = int(len(sub))
    _crests = crest_map()
    _comp_logos = _comp_logo_map()
    page = sub.sort_values("date", ascending=False).iloc[offset:offset + limit]
    records = []
    for _, r in page.iterrows():
        ht = ""
        if "home_ht_goals" in r and pd.notna(r.get("home_ht_goals")) and pd.notna(r.get("away_ht_goals")):
            ht = f"{int(r['home_ht_goals'])}–{int(r['away_ht_goals'])}"
        records.append({
            "date": str(pd.Timestamp(r["date"]).date()),
            "league": str(r["league"]) if "league" in r else league,
            "home": str(r["home_team"]), "away": str(r["away_team"]),
            "home_crest": _crests.get(str(r["home_team"])), "away_crest": _crests.get(str(r["away_team"])),
            "score": f"{int(r['home_goals'])}–{int(r['away_goals'])}",
            "ht_score": ht, "status": "FT",
            "comp_logo": _comp_logos.get(str(r["league"]) if "league" in r else league),
        })
    return {"total": total, "offset": offset, "limit": limit, "matches": records}


def build_match_detail(df, league: str, date: str, home: str, away: str) -> dict:
    from analysis.form_analysis import head_to_head, recent_form, venue_split
    sub = league_subset(df, league)
    target_date = pd.Timestamp(date)
    mask = ((sub["date"].dt.date == target_date.date())
            & (sub["home_team"].astype(str) == home) & (sub["away_team"].astype(str) == away))
    hits = sub[mask]
    if not len(hits):
        raise ValueError(f"Match not found: {date} {home} vs {away} ({league})")
    r = hits.iloc[0]
    def ctx(team, venue):
        s = venue_split(sub, team, venue)
        return {
            "team": team, "form5": recent_form(sub, team, 5), "form10": recent_form(sub, team, 10),
            "venue_split": s,
        }
    return {
        "date": str(target_date.date()), "league": str(r["league"]) if "league" in r else league,
        "home": home, "away": away,
        "home_goals": int(r["home_goals"]), "away_goals": int(r["away_goals"]),
        "home_ht_goals": int(r["home_ht_goals"]) if "home_ht_goals" in r and pd.notna(r.get("home_ht_goals")) else None,
        "away_ht_goals": int(r["away_ht_goals"]) if "away_ht_goals" in r and pd.notna(r.get("away_ht_goals")) else None,
        "home_ctx": ctx(home, "home"), "away_ctx": ctx(away, "away"),
        "head_to_head": head_to_head(sub, home, away),
    }


import pandas as pd  # noqa: E402  (used in build_team series dates)


# --------------------------------------------------------------------------
# HTTP API
# --------------------------------------------------------------------------
class PredictRequest(BaseModel):
    league: str = "All"
    home: str
    away: str
    odds: dict | None = None


class TeamRequest(BaseModel):
    league: str = "All"
    team: str


@app.get("/api/crest")
def crest_proxy(url: str, request=None):
    """Same-origin crest cache (allowlisted hosts only).

    Prevents browsers from making hundreds of direct requests to
    Wikimedia/ESPN (which rate-limits bursts with HTTP 429). Responses
    are cached in memory for 7 days and served with long-lived cache
    headers; upstream failures return 502 so the UI falls back cleanly."""
    from urllib.parse import urlparse
    from fastapi.responses import Response
    import requests as _requests
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in CREST_ALLOWED_HOSTS:
        raise HTTPException(status_code=400, detail="Crest URL host not allowed")
    now = time.time()
    with CREST_PROXY_LOCK:
        cached = CREST_PROXY_CACHE.get(url)
        if cached and now - cached[0] < CREST_PROXY_TTL_SECONDS:
            _, content, content_type = cached
            return Response(content=content, media_type=content_type,
                            headers={"Cache-Control": "public, max-age=604800, immutable"})
    try:
        upstream = _requests.get(url, headers={
            "User-Agent": "FootballIntelligence/1.0 (personal project; https://github.com/Revis17/football-intelligence)"
        }, timeout=20)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Crest fetch failed: {exc}")
    if upstream.status_code != 200:
        raise HTTPException(status_code=502, detail=f"Upstream crest returned HTTP {upstream.status_code}")
    content_type = upstream.headers.get("content-type", "image/png").split(";")[0].strip().lower()
    if not content_type.startswith("image/"):
        raise HTTPException(status_code=502, detail="Upstream crest was not an image")
    content = upstream.content
    if len(content) > 2_000_000:
        raise HTTPException(status_code=502, detail="Upstream crest too large")
    with CREST_PROXY_LOCK:
        CREST_PROXY_CACHE[url] = (now, content, content_type)
    return Response(content=content, media_type=content_type,
                    headers={"Cache-Control": "public, max-age=604800, immutable"})


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/meta")
def meta():
    return build_meta(load_df())


@app.get("/api/teams")
def teams(league: str = "All"):
    return {"teams": team_names(league_subset(load_df(), league))}


@app.post("/api/predict")
def predict(req: PredictRequest):
    try:
        return build_predict(load_df(), req.league, req.home, req.away, odds=req.odds)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/api/team")
def team(req: TeamRequest):
    try:
        return build_team(load_df(), req.league, req.team)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.get("/api/league")
def league(league: str = "All", season: str | None = None, as_of: str | None = None):
    return build_league(load_df(), league, season=season, as_of=as_of)


@app.get("/api/matches")
def matches(league: str = "All", team: str | None = None, limit: int = 100, offset: int = 0):
    return build_matches(load_df(), league, team or None,
                         limit=max(1, min(limit, 500)), offset=max(0, offset))


@app.get("/api/match-detail")
def match_detail(league: str, date: str, home: str, away: str):
    try:
        return build_match_detail(load_df(), league, date, home, away)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.get("/api/backtest")
def backtest(league: str = "All", step: int = 5, _guard=Depends(require_token)):
    return build_backtest(load_df(), league, step=max(1, min(step, 20)))


# --------------------------------------------------------------------------
# Expansion endpoints: competitions / teams / match centre / Monte Carlo /
# players / sync
# --------------------------------------------------------------------------
def build_competitions(df, country: str | None = None, continent: str | None = None) -> list[dict]:
    from data_collection.european_leagues import COMPETITIONS
    from database.db import load_competitions
    db_rows: dict[str, dict] = {}
    try:
        cdf = load_competitions()
        if len(cdf):
            db_rows = {str(r["key"]): r for _, r in cdf.iterrows()}
    except Exception:
        db_rows = {}
    out = []
    for key, e in COMPETITIONS.items():
        row = db_rows.get(key, {})
        league_matches = df[df["league"].astype(str) == e["name"]] if len(df) and "league" in df.columns else df.iloc[0:0]
        teams_set = set()
        if len(league_matches):
            teams_set = set(league_matches["home_team"].astype(str)) | set(league_matches["away_team"].astype(str))
        rec = {
            "key": key, "name": e["name"], "country": e["country"], "continent": "Europe",
            "type": "cup" if e["category"] == "europe_cup" else "league",
            "logo_url": (_crest_proxy_url(row.get("logo_url")) if hasattr(row, "get") else None),
            "current_season": (row.get("current_season") if hasattr(row, "get") else None),
            "api_code": e.get("api_code"), "div_code": e.get("div_code"),
            "matches": int(len(league_matches)), "teams": len(teams_set),
            "category": e["category"],
        }
        if country and rec["country"].lower() != country.lower():
            continue
        if continent and rec["continent"].lower() != continent.lower():
            continue
        out.append(rec)
    return sorted(out, key=lambda r: (r["country"], r["name"]))


def build_all_teams(df, league: str | None = None, country: str | None = None, q: str | None = None) -> list[dict]:
    from data_collection.providers import LocalDatabaseProvider
    from database.db import load_teams as _lt
    derived = {r["name"]: r for r in LocalDatabaseProvider().derived_teams(df)}
    try:
        tdf = _lt()
        for _, r in tdf.iterrows():
            name = str(r["name"])
            if name in derived:
                for f in ["short_name", "country", "league", "crest_url", "primary_color", "stadium", "website"]:
                    if r.get(f) not in (None, ""):
                        derived[name][f] = r[f]
    except Exception:
        pass
    played: dict[str, int] = {}
    if len(df):
        for t, c in df["home_team"].value_counts().items():
            played[str(t)] = played.get(str(t), 0) + int(c)
        for t, c in df["away_team"].value_counts().items():
            played[str(t)] = played.get(str(t), 0) + int(c)
    out = []
    for name, rec in derived.items():
        item = {**rec, "played": played.get(name, 0)}
        if league and item.get("league") != league:
            continue
        if country and str(item.get("country") or "").lower() != country.lower():
            continue
        if q and q.lower() not in name.lower():
            continue
        out.append(item)
    return sorted(out, key=lambda r: (str(r.get("country") or ""), str(r.get("league") or ""), r["name"]))


def build_match_center(df, league: str = "All", status: str = "completed", limit: int = 30) -> dict:
    if status == "live":
        return {"status_filter": status, "total": 0, "matches": [],
                "note": "No live provider configured; local data contains completed historical matches only. "
                        "Set FOOTBALL_DATA_API_KEY and sync to populate live fixtures."}
    if status == "upcoming":
        import datetime as _dt
        from database.db import load_fixtures
        fx = load_fixtures(league=league if league != "All" else None)
        if len(fx):
            fx = fx[fx["date"] >= pd.Timestamp(_dt.date.today())]
        played = set()
        if len(df):
            played = {(str(pd.Timestamp(r["date"]).date()), str(r["home_team"]), str(r["away_team"]),
                       str(r["league"]) if "league" in r else league) for _, r in df.iterrows()}
        crests, comp_logos = crest_map(), _comp_logo_map()
        records = []
        for _, r in fx.iterrows():
            key = (str(pd.Timestamp(r["date"]).date()), str(r["home_team"]), str(r["away_team"]), str(r["league"]))
            if key in played:
                continue
            records.append({
                "date": key[0], "league": key[3], "home": key[1], "away": key[2],
                "home_crest": crests.get(key[1]), "away_crest": crests.get(key[2]),
                "score": "vs", "ht_score": "", "status": "upcoming",
                "comp_logo": comp_logos.get(key[3]),
            })
        return {"status_filter": status, "total": len(records), "matches": records[:limit],
                "note": None if records else "No upcoming fixtures in local data yet — "
                "run scripts/import_openfootball.py (2026-27 files include scoreless fixtures)."}
    res = build_matches(df, league, None, limit=limit)
    return {"status_filter": status, "total": res["total"], "matches": res["matches"]}


def build_montecarlo(df, league: str, home: str, away: str, n: int = 100_000, seed: int = 42) -> dict:
    from models.monte_carlo import simulate
    from models.xg_model import estimate_lambdas_xg
    sub = league_subset(df, league)
    if home not in team_names(sub) or away not in team_names(sub):
        raise ValueError(f"Teams not found in league '{league}': {home} / {away}")
    est = estimate_lambdas_xg(sub, home, away)
    result = simulate(est["lambda_home"], est["lambda_away"], n=n, seed=seed)
    result.update({"home": home, "away": away, "league": league})
    return result


def build_players(league: str | None = None, team: str | None = None) -> dict:
    from database.db import connect as _connect, init_db as _init
    _init()
    with _connect() as conn:
        rows = conn.execute("SELECT * FROM players ORDER BY team_name, name").fetchall()
    players = [dict(r) for r in rows]
    if league:
        players = [p for p in players if str(p.get("league") or "") == league]
    if team:
        players = [p for p in players if str(p.get("team_name") or "") == team]
    return {
        "available": len(players) > 0, "players": players,
        "note": ("Player data present in local database." if players else
                 "No player provider configured (openfootball results contain no player data; "
                 "football-data.org team endpoint has no player stats). Stats are never invented — "
                 "sync from a licensed player-data provider to populate this page."),
    }


def build_sync_status(df) -> dict:
    from data_collection.providers import all_providers_health
    from database.db import load_last_sync
    coverage = []
    for comp in build_competitions(df):
        coverage.append({"name": comp["name"], "country": comp["country"],
                         "matches": comp["matches"], "teams": comp["teams"],
                         "has_logo": bool(comp.get("logo_url"))})
    return {
        "last_sync": load_last_sync(),
        "providers": all_providers_health(),
        "coverage": coverage,
        "logos": {"with_crest": sum(1 for c in coverage if c["teams"] and c["has_logo"]),
                  "note": "Competition/team crests appear only when a provider (API key) supplies them; otherwise monogram avatars are shown."},
    }


def build_seasons(df, league: str) -> dict:
    sub = league_subset(df, league)
    labels = set()
    if len(sub):
        for d in pd.to_datetime(sub["date"]):
            if league in CALENDAR_LEAGUES:
                labels.add(str(d.year))
            else:
                y = d.year if d.month >= 8 else d.year - 1
                labels.add(f"{y}/{str(y + 1)[-2:]}")
    return {"league": league, "seasons": sorted(labels, reverse=True)}


def build_insights(df) -> dict:
    """Current-form insights across all leagues (computed from imported results)."""
    if df is None or len(df) == 0:
        return {"hottest_form": [], "best_attack": [], "best_defence": []}
    home = df.assign(team=df["home_team"].astype(str), gf=df["home_goals"].astype(int),
                     ga=df["away_goals"].astype(int))[["date", "league", "team", "gf", "ga"]]
    away = df.assign(team=df["away_team"].astype(str), gf=df["away_goals"].astype(int),
                     ga=df["home_goals"].astype(int))[["date", "league", "team", "gf", "ga"]]
    long = pd.concat([home, away]).sort_values(["team", "date"])
    long["pts"] = np.where(long["gf"] > long["ga"], 3, np.where(long["gf"] == long["ga"], 1, 0))
    crests = crest_map()
    form_rows, attack_rows, defence_rows = [], [], []
    last5_pts: dict[str, int] = {}
    last5_gd: dict[str, int] = {}
    team_league: dict[str, str] = {}
    for team, g in long.groupby("team"):
        last5, last10 = g.tail(5), g.tail(10)
        league_name = str(g.iloc[-1]["league"]) if "league" in g else "Unknown"
        form_rows.append({"team": team, "league": league_name, "crest_url": crests.get(team),
                          "value": int(last5["pts"].sum()),
                          "detail": f"GD {int(last5['gf'].sum() - last5['ga'].sum()):+d} · last 5"})
        last5_pts[team] = int(last5["pts"].sum())
        last5_gd[team] = int(last5["gf"].sum() - last5["ga"].sum())
        team_league[team] = league_name
        if len(last10) >= 8:
            attack_rows.append({"team": team, "league": league_name, "crest_url": crests.get(team),
                                "value": round(float(last10["gf"].mean()), 2),
                                "detail": f"{float(last10['gf'].mean()):.2f} goals/game (last 10)"})
            defence_rows.append({"team": team, "league": league_name, "crest_url": crests.get(team),
                                 "value": round(float((last10["ga"] == 0).mean()), 3),
                                 "detail": f"{float((last10['ga'] == 0).mean() * 100):.0f}% clean sheets (last 10) · conceded {float(last10['ga'].mean()):.2f}/game"})
    form_rows.sort(key=lambda r: (-r["value"], r["team"]))
    attack_rows.sort(key=lambda r: (-r["value"], r["team"]))
    defence_rows.sort(key=lambda r: (-r["value"], r["team"]))
    # Momentum risers/fallers: league position vs last-5 form rank divergence
    risers, fallers = [], []
    try:
        from analysis.league_analysis import league_table as _lt
        crests_i = crest_map()
        for league_name in sorted(df["league"].astype(str).unique()):
            if league_name.startswith("UEFA"):
                continue  # cup league-phase positions aren't comparable to domestic form
            sub_l = league_subset(df, league_name)
            season_sub, _lbl = _season_window(sub_l, league_name)
            table = _lt(season_sub).reset_index(drop=True)
            if len(table) < 8:
                continue
            form_sorted = sorted(table["team"].astype(str),
                                 key=lambda t: (-last5_pts.get(t, 0), -last5_gd.get(t, 0), t))
            form_rank = {t: i + 1 for i, t in enumerate(form_sorted)}
            for idx, row in table.iterrows():
                team = str(row["team"])
                diff = (int(idx) + 1) - form_rank.get(team, int(idx) + 1)
                rec = {"team": team, "league": league_name, "crest_url": crests_i.get(team),
                       "value": diff,
                       "detail": f"{'↑' if diff > 0 else '↓'}{abs(diff)} places · {last5_pts.get(team, 0)} pts last 5"}
                if diff >= 3:
                    risers.append(rec)
                elif diff <= -3:
                    fallers.append(rec)
        risers.sort(key=lambda r: (-r["value"], r["team"]))
        fallers.sort(key=lambda r: (r["value"], r["team"]))
    except Exception:
        risers, fallers = [], []
    return {"hottest_form": form_rows[:5], "best_attack": attack_rows[:5], "best_defence": defence_rows[:5],
            "risers": risers[:5], "fallers": fallers[:5]}


@app.get("/api/standings/live")
def standings_live(league: str, season: str = "2026-27"):
    from data_collection.live_standings import fetch_live_standings, normalize_tokens
    try:
        payload = fetch_live_standings(league, season=season)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Live standings fetch failed: {exc}")
    crests = crest_map()
    crests_items = [(name, url, normalize_tokens(name)) for name, url in crests.items()]  # already proxied
    for row in payload["rows"]:
        _tname = row.get("team") or row.get("name") or ""
        row.setdefault("team", _tname)
        url = crests.get(_tname) or _crest_proxy_url(row.get("crest_url"))
        if not url:
            tt = normalize_tokens(_tname)
            best, best_score = None, 0.0
            for cname, curl, ctoks in crests_items:
                if not tt or not ctoks:
                    continue
                score = len(tt & ctoks) / max(1, min(len(tt), len(ctoks)))
                if score > best_score:
                    best, best_score = curl, score
            if best_score >= 0.6:
                url = best
        row["crest_url"] = url
    return payload


@app.get("/api/seasons")
def seasons(league: str = "All"):
    return build_seasons(load_df(), league)


@app.get("/api/insights")
def insights():
    return build_insights(load_df())


# --------------------------------------------------------------------------
# Crypto payments (donations + sponsor invoices). Wallet addresses come
# ONLY from host environment variables — never hard-coded, never invented.
# --------------------------------------------------------------------------
import io as _io  # noqa: E402

CRYPTO_COINS = {
    "BTC": ("Bitcoin (BTC)", "Bitcoin", "CRYPTO_BTC_ADDRESS"),
    "ETH": ("Ethereum (ETH)", "Ethereum ERC20", "CRYPTO_ETH_ADDRESS"),
    "USDT": ("Tether (USDT)", "Tether TRC20", "CRYPTO_USDT_ADDRESS"),
    "LTC": ("Litecoin (LTC)", "Litecoin", "CRYPTO_LTC_ADDRESS"),
}


def _crypto_config() -> dict:
    coins = {}
    for code, (label, network, env) in CRYPTO_COINS.items():
        addr = os.environ.get(env, "").strip()
        if addr:
            coins[code] = {"label": label, "network": network,
                           "address": addr, "address_hint": "…" + addr[-6:]}
    return {
        "coins": coins,
        "invoice_configured": bool(os.environ.get("NOWPAYMENTS_API_KEY")),
        "note": ("Set CRYPTO_BTC_ADDRESS / CRYPTO_ETH_ADDRESS / CRYPTO_USDT_ADDRESS / "
                 "CRYPTO_LTC_ADDRESS in the host's secret settings to enable donations. "
                 "Set NOWPAYMENTS_API_KEY to enable crypto invoice links for sponsors."),
    }


@app.get("/api/crypto/config")
def crypto_config():
    return _crypto_config()


@app.get("/api/crypto/qr/{coin}")
def crypto_qr(coin: str):
    from fastapi.responses import Response
    coin = coin.upper()
    entry = CRYPTO_COINS.get(coin)
    if not entry:
        raise HTTPException(status_code=404, detail=f"Unknown coin: {coin}")
    address = os.environ.get(entry[2], "").strip()
    if not address:
        raise HTTPException(status_code=404, detail=f"{coin} donations not configured")
    import qrcode
    img = qrcode.make(address)
    buf = _io.BytesIO()
    img.save(buf, format="PNG")
    return Response(content=buf.getvalue(), media_type="image/png")


class CryptoInvoiceRequest(BaseModel):
    amount_usd: float
    description: str = "Football Intelligence sponsorship/support"


@app.post("/api/payments/crypto-invoice", dependencies=[Depends(require_token)])
def crypto_invoice(req: CryptoInvoiceRequest):
    """Create a NOWPayments invoice (sponsor/supporter pays by crypto).

    Requires NOWPAYMENTS_API_KEY in host secrets. The payer lands on a
    hosted checkout (card/coin selection handled by NOWPayments); enable
    IPN webhook verification in your NOWPayments dashboard for automatic
    fulfilment, or confirm payment manually and activate manually.
    """
    import requests as _requests
    key = os.environ.get("NOWPAYMENTS_API_KEY", "")
    if not key:
        raise HTTPException(status_code=400,
                            detail="Crypto invoices not configured (set NOWPAYMENTS_API_KEY on the host).")
    if req.amount_usd <= 0:
        raise HTTPException(status_code=400, detail="amount_usd must be positive")
    try:
        resp = _requests.post(
            "https://api.nowpayments.io/v1/invoice",
            headers={"x-api-key": key, "Content-Type": "application/json"},
            json={"price_amount": float(req.amount_usd), "price_currency": "usd",
                  "order_description": req.description[:200]},
            timeout=30)
        data = resp.json()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"NOWPayments request failed: {exc}")
    if resp.status_code != 201 or not data.get("invoice_url"):
        raise HTTPException(status_code=502, detail=f"NOWPayments error: {data.get('message', resp.status_code)}")
    return {"invoice_url": data["invoice_url"], "payment_id": data.get("id"),
            "amount_usd": float(req.amount_usd)}


@app.get("/api/competitions")
def competitions(country: str | None = None, continent: str | None = None):
    return {"competitions": build_competitions(load_df(), country, continent)}


@app.get("/api/all-teams")
def all_teams(league: str | None = None, country: str | None = None, q: str | None = None):
    return {"teams": build_all_teams(load_df(), league, country, q)}


@app.get("/api/match-center")
def match_center(league: str = "All", status: str = "completed", limit: int = 30):
    return build_match_center(load_df(), league, status, limit=max(1, min(limit, 200)))


class MonteCarloRequest(BaseModel):
    league: str = "All"
    home: str
    away: str
    n: int = 100_000
    seed: int = 42


@app.post("/api/montecarlo")
def montecarlo(req: MonteCarloRequest, _guard=Depends(require_token)):
    try:
        return build_montecarlo(load_df(), req.league, req.home, req.away, n=req.n, seed=req.seed)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.get("/api/players")
def players(league: str | None = None, team: str | None = None):
    return build_players(league, team)


@app.get("/api/sync/status")
def sync_status():
    return build_sync_status(load_df())


class SyncRequest(BaseModel):
    source: str = "local"
    competition: str = "ucl"


@app.post("/api/sync")
def run_sync(req: SyncRequest, _guard=Depends(require_token)):
    import importlib.util
    spec = importlib.util.spec_from_file_location("sync_data", ROOT / "scripts" / "sync_data.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    try:
        details = mod.sync_local() if req.source == "local" else mod.sync_api(req.competition)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"sync failed: {exc}")
    return {"status": "done", "source": req.source, "details": details}




# --------------------------------------------------------------------------
# News (public RSS: BBC Sport + Guardian Football; cached 15 min)
# --------------------------------------------------------------------------
NEWS_FEEDS = [
    ("BBC Sport", "https://feeds.bbci.co.uk/sport/football/rss.xml"),
    ("The Guardian Football", "https://www.theguardian.com/football/rss"),
]
NEWS_CACHE: dict = {"ts": 0.0, "data": None}
NEWS_TTL_SECONDS = 900


def _parse_rss(xml_bytes: bytes, source: str, limit: int = 25) -> list[dict]:
    import html as _html
    import re as _re
    import xml.etree.ElementTree as _ET
    from email.utils import parsedate_to_datetime
    root = _ET.fromstring(xml_bytes)
    out = []
    for item in root.findall(".//item")[:50]:
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        desc_raw = (item.findtext("description") or "")
        desc = _re.sub(r"<[^>]+>", " ", _html.unescape(desc_raw))
        desc = _re.sub(r"\s+", " ", desc).strip()
        published = ""
        raw_date = (item.findtext("pubDate") or "").strip()
        if raw_date:
            try:
                dt = parsedate_to_datetime(raw_date)
                if dt is not None:
                    if dt.tzinfo is None:
                        from datetime import timezone as _tz
                        dt = dt.replace(tzinfo=_tz.utc)
                    published = dt.astimezone().isoformat(timespec="minutes")
            except Exception:
                published = raw_date
        if title and link:
            out.append({"title": title, "link": link, "description": desc[:280],
                        "published": published, "source": source})
        if len(out) >= limit:
            break
    return out


def build_news(limit: int = 30) -> dict:
    now = time.time()
    if NEWS_CACHE["data"] is not None and now - NEWS_CACHE["ts"] < NEWS_TTL_SECONDS:
        items = NEWS_CACHE["data"]["items"][:limit]
        return {"items": items, "sources": NEWS_CACHE["data"]["sources"],
                "fetched_at": NEWS_CACHE["data"]["fetched_at"],
                "note": "cached (refreshes every 15 minutes)"}
    import requests as _requests
    from datetime import datetime, timezone
    items: list[dict] = []
    sources_ok: list[str] = []
    for source_name, url in NEWS_FEEDS:
        try:
            resp = _requests.get(url, headers={
                "User-Agent": "FootballIntelligence/1.0 (personal project; https://github.com/Revis17/football-intelligence)"}, timeout=25)
            if resp.status_code != 200:
                continue
            parsed = _parse_rss(resp.content, source_name, limit=20)
        except Exception:
            continue
        if parsed:
            items.extend(parsed)
            sources_ok.append(source_name)
    seen = set()
    unique = []
    for it in items:
        key = it["link"]
        if key not in seen:
            seen.add(key)
            unique.append(it)
    unique.sort(key=lambda x: x.get("published", ""), reverse=True)
    payload = {"items": unique[:limit], "sources": sources_ok,
               "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "note": "Headlines link to the publisher's article. Refreshes every 15 minutes."}
    NEWS_CACHE["ts"] = now
    NEWS_CACHE["data"] = payload
    return payload


@app.get("/api/news")
def news(limit: int = 30):
    return build_news(limit=max(1, min(limit, 60)))


# static assets (logo) then the premium frontend at /
app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")
app.mount("/", StaticFiles(directory=str(ROOT / "frontend"), html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    # Cloud hosts inject PORT and require binding 0.0.0.0; locally we stay
    # on 127.0.0.1 unless HOST is set explicitly (safe default).
    _host = os.environ.get("HOST") or ("0.0.0.0" if os.environ.get("PORT") else "127.0.0.1")
    uvicorn.run(app, host=_host, port=int(os.environ.get("PORT", "8600")))
