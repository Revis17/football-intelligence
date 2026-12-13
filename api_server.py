"""Premium web app — FastAPI backend for the custom frontend (frontend/).

Serves the hand-built premium UI at / and a small JSON API that reuses the
exact same prediction engine as the Streamlit app (single source of truth).

Run:  python api_server.py          # http://127.0.0.1:8600
      PORT=9000 python api_server.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi import FastAPI, HTTPException  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel  # noqa: E402

app = FastAPI(title="Football Intelligence API")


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
def build_meta(df) -> dict:
    counts = {}
    if len(df) and "league" in df.columns:
        counts = {str(k): int(v) for k, v in df["league"].value_counts().items()}
    return {
        "matches": int(len(df)),
        "leagues": sorted(counts),
        "counts": counts,
        "teams": team_names(df),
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
    mk = result["markets"]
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
    for _, r in series.tail(15).iterrows():
        is_home = str(r["home_team"]) == team
        gf_r = int(r["home_goals"] if is_home else r["away_goals"])
        ga_r = int(r["away_goals"] if is_home else r["home_goals"])
        recent.append({
            "date": str(pd.Timestamp(r["date"]).date()),
            "opponent": str(r["away_team"] if is_home else r["home_team"]),
            "venue": "H" if is_home else "A",
            "score": f"{gf_r}–{ga_r}",
            "result": "W" if gf_r > ga_r else ("D" if gf_r == ga_r else "L"),
        })
    summary["recent_results"] = list(reversed(recent))
    return summary


def build_league(df, league: str) -> dict:
    from analysis.form_analysis import recent_form
    from analysis.league_analysis import league_summary, league_table
    sub = league_subset(df, league)
    # Standings = latest season in the data. European league seasons start
    # in August; if the Aug-window has <20 matches (tiny snapshot), fall
    # back to the last 365 days (calendar-year leagues). Summary = all seasons.
    season_sub, season_label = sub, "all imported seasons"
    if len(sub) >= 20:
        maxd = pd.Timestamp(sub["date"].max())
        if league in {"Eliteserien", "Allsvenskan"}:
            # calendar-year seasons (Mar-Nov): window from Jan 1 of max year
            cand = sub[sub["date"] >= pd.Timestamp(maxd.year, 1, 1)]
            if len(cand) >= 20:
                season_sub = cand
                season_label = f"latest season (from {maxd.year}-01-01)"
        else:
            start_year = maxd.year if maxd.month >= 8 else maxd.year - 1
            cand = sub[sub["date"] >= pd.Timestamp(start_year, 8, 1)]
            if len(cand) >= 20:
                season_sub = cand
                season_label = f"latest season (from {start_year}-08-01)"
            elif len(cand) > 0:
                cand365 = sub[sub["date"] >= maxd - pd.Timedelta(days=365)]
                if len(cand365) > len(cand):
                    season_sub = cand365
                    season_label = "last 12 months of imported data"
    table = league_table(season_sub).to_dict(orient="records")
    for row in table:  # last-5 form per team, for standings display
        row["form5"] = recent_form(sub, str(row["team"]), 5).get("form", "")
    return {
        "league": league,
        "season": season_label,
        "season_matches": int(len(season_sub)),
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
            "score": f"{int(r['home_goals'])}–{int(r['away_goals'])}",
            "ht_score": ht,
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
def league(league: str = "All"):
    return build_league(load_df(), league)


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
def backtest(league: str = "All", step: int = 5):
    return build_backtest(load_df(), league, step=max(1, min(step, 20)))


# static assets (logo) then the premium frontend at /
app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")
app.mount("/", StaticFiles(directory=str(ROOT / "frontend"), html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=os.environ.get("HOST", "127.0.0.1"),
                port=int(os.environ.get("PORT", "8600")))
