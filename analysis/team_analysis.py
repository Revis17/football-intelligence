"""Team-level summary combining form, splits, efficiency and xG."""
from __future__ import annotations

import pandas as pd

from analysis.form_analysis import recent_form, rest_days, schedule_congestion, venue_split
from models.elo import EloSystem


def team_summary(df: pd.DataFrame, team: str, reference=None, elo: EloSystem | None = None) -> dict:
    if df is None or len(df) == 0:
        return {"team": team, "played": 0}
    sub = df[(df["home_team"] == team) | (df["away_team"] == team)].sort_values("date")
    if len(sub) == 0:
        return {"team": team, "played": 0}
    gf = sum(r["home_goals"] if r["home_team"] == team else r["away_goals"] for _, r in sub.iterrows())
    ga = sum(r["away_goals"] if r["home_team"] == team else r["home_goals"] for _, r in sub.iterrows())
    xg_for = xga_for = None
    if "home_xg" in sub.columns and sub["home_xg"].notna().sum() >= 3:
        vals_f, vals_a = [], []
        for _, r in sub.iterrows():
            if r["home_team"] == team:
                if pd.notna(r.get("home_xg")): vals_f.append(r["home_xg"])
                if pd.notna(r.get("away_xga")): vals_a.append(r["away_xga"])
            else:
                if pd.notna(r.get("away_xg")): vals_f.append(r["away_xg"])
                if pd.notna(r.get("home_xga")): vals_a.append(r["home_xga"])
        if vals_f:
            xg_for = float(sum(vals_f) / len(vals_f)); xga_for = float(sum(vals_a) / len(vals_a))
    n = len(sub)
    return {
        "team": team, "played": n,
        "form5": recent_form(df, team, 5), "form10": recent_form(df, team, 10),
        "home": venue_split(df, team, "home"), "away": venue_split(df, team, "away"),
        "gf_avg": gf / n, "ga_avg": ga / n,
        "xg_avg": xg_for, "xga_avg": xga_for,
        "xg_note": "actual xG from data" if xg_for is not None else "xG not available in data (not estimated)",
        "elo": elo.rating(team) if elo else None,
        "rest_days": rest_days(df, team, reference),
        "matches_last_14d": schedule_congestion(df, team, reference),
        "offensive_efficiency": (gf / n) , "defensive_efficiency": (ga / n),
    }
