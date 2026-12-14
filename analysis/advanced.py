"""Advanced team analysis: momentum index, defensive & attacking profiles.

Every component is computed only from columns actually present in the data.
Missing inputs (xG, shots) yield None components and the composite index
is renormalised over available components — never imputed with invented
values.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from models.elo import EloSystem


def _team_rows(df: pd.DataFrame, team: str) -> pd.DataFrame:
    sub = df[(df["home_team"] == team) | (df["away_team"] == team)].copy()
    sub = sub.sort_values("date")
    sub["gf"] = np.where(sub["home_team"] == team, sub["home_goals"], sub["away_goals"])
    sub["ga"] = np.where(sub["home_team"] == team, sub["away_goals"], sub["home_goals"])
    sub["pts"] = np.where(sub["gf"] > sub["ga"], 3, np.where(sub["gf"] == sub["ga"], 1, 0))
    return sub


def _last_n(df: pd.DataFrame, team: str, n: int, reference=None) -> pd.DataFrame:
    sub = _team_rows(df, team)
    if reference is not None:
        sub = sub[sub["date"] <= pd.to_datetime(reference)]
    return sub.tail(n)


def team_momentum(df: pd.DataFrame, team: str, n: int = 10, reference=None) -> dict:
    """Composite 0-100 momentum index with transparent components.

    Components (each scaled 0-100):
    - form: points per game over last n (recency-weighted, half-life n/2 matches) /3
    - goal_diff: (goals for - against)/game mapped [-2,+2] -> [0,100]
    - opponent_adjusted: actual score minus Elo expected score over last n
      (positive = performing above expectation vs opponent strength)
    - xgd: (xG - xGA)/game mapped [-1.5,+1.5] -> [0,100] (only if xG present)
    Weights: form .35, goal_diff .25, opponent .25, xgd .15 (renormalised
    over available components).
    """
    sub = _last_n(df, team, n, reference)
    if len(sub) == 0:
        return {"team": team, "index": None, "components": {}, "n_matches": 0}
    weights_decay = np.array([0.5 ** ((len(sub) - 1 - i) / max(n / 2, 1)) for i in range(len(sub))])
    pts_rate = float(np.average(sub["pts"], weights=weights_decay)) / 3.0
    gd_per_game = float(np.average(sub["gf"] - sub["ga"], weights=weights_decay))
    components = {
        "form": {"value": round(pts_rate * 100, 1), "weight": 0.35,
                 "detail": f"{(pts_rate*3):.2f} pts/game (recency-weighted, last {len(sub)})"},
        "goal_diff": {"value": round(float(np.clip((gd_per_game + 2) / 4, 0, 1) * 100), 1), "weight": 0.25,
                      "detail": f"{gd_per_game:+.2f} goal difference/game (last {len(sub)})"},
    }
    # opponent-strength adjustment via pre-match Elo expectations
    try:
        elo = EloSystem()
        residuals, dates_seen = [], set()
        full = df.sort_values("date")
        for _, r in full.iterrows():
            if r["home_team"] == team or r["away_team"] == team:
                eh = EloSystem.expected(elo.rating(str(r["home_team"])), elo.rating(str(r["away_team"])),
                                        elo.home_advantage)
                act = 1.0 if r["home_goals"] > r["away_goals"] else (0.5 if r["home_goals"] == r["away_goals"] else 0.0)
                resid = (act - eh) if r["home_team"] == team else ((1 - act) - (1 - eh))
                residuals.append(resid)
            elo.update(str(r["home_team"]), str(r["away_team"]), int(r["home_goals"]), int(r["away_goals"]))
        if residuals:
            last = residuals[-len(sub):]
            opp_adj = float(np.clip((np.mean(last) + 0.5) / 1.0, 0, 1) * 100)
            components["opponent_adjusted"] = {
                "value": round(opp_adj, 1), "weight": 0.25,
                "detail": f"{np.mean(last):+.2f} avg score above Elo expectation (last {len(last)})"}
    except Exception:
        pass
    # xG difference component (only when xG columns exist with coverage)
    if {"home_xg", "away_xg", "home_xga", "away_xga"} <= set(sub.columns):
        xgf, xga = [], []
        for _, r in sub.iterrows():
            if r["home_team"] == team:
                if pd.notna(r.get("home_xg")): xgf.append(r["home_xg"])
                if pd.notna(r.get("away_xga")): xga.append(r["away_xga"])
            else:
                if pd.notna(r.get("away_xg")): xgf.append(r["away_xg"])
                if pd.notna(r.get("home_xga")): xga.append(r["home_xga"])
        if len(xgf) >= 3:
            xgd = float(np.mean(xgf) - np.mean(xga))
            components["xgd"] = {"value": round(float(np.clip((xgd + 1.5) / 3, 0, 1) * 100), 1),
                                 "weight": 0.15,
                                 "detail": f"{xgd:+.2f} xG difference/game (n={len(xgf)})"}
    total_w = sum(c["weight"] for c in components.values())
    index = sum(c["value"] * c["weight"] for c in components.values()) / total_w
    return {"team": team, "index": round(float(index), 1), "components": components,
            "n_matches": int(len(sub)),
            "note": "Weights renormalised over available components; missing xG is excluded, never imputed."}


def defensive_analysis(df: pd.DataFrame, team: str) -> dict:
    sub = _team_rows(df, team)
    if len(sub) == 0:
        return {"team": team, "played": 0}
    league_ga = float(np.mean(list(df["home_goals"]) + list(df["away_goals"])))
    def block(rows):
        if len(rows) == 0:
            return {"played": 0}
        opp_shots = None
        cols = [c for c in ["home_shots", "away_shots"] if c in rows.columns]
        if len(cols) == 2:
            vals = np.where(rows["home_team"] == team, rows["away_shots"], rows["home_shots"])
            vals = pd.to_numeric(pd.Series(vals), errors="coerce").dropna()
            opp_shots = round(float(vals.mean()), 2) if len(vals) else None
        return {
            "played": int(len(rows)),
            "clean_sheet_pct": round(float((rows["ga"] == 0).mean()), 3),
            "conceded_per_match": round(float(rows["ga"].mean()), 2),
            "opponent_shots_per_match": opp_shots,
        }
    home_rows = sub[sub["home_team"] == team]
    away_rows = sub[sub["away_team"] == team]
    overall = block(sub)
    overall["defensive_efficiency"] = round(overall["conceded_per_match"] / league_ga, 3) if league_ga else None
    overall["league_goals_per_team_per_match"] = round(league_ga, 2)
    return {"team": team, "overall": overall, "home": block(home_rows), "away": block(away_rows)}


def attacking_analysis(df: pd.DataFrame, team: str) -> dict:
    sub = _team_rows(df, team)
    if len(sub) == 0:
        return {"team": team, "played": 0}
    def maybe_mean(vals):
        vals = pd.to_numeric(pd.Series(list(vals)), errors="coerce").dropna()
        return round(float(vals.mean()), 3) if len(vals) else None
    xg_vals, sot_vals, shots_vals = [], [], []
    for _, r in sub.iterrows():
        home = r["home_team"] == team
        if "home_xg" in sub.columns and pd.notna(r.get("home_xg" if home else "away_xg")):
            xg_vals.append(r["home_xg"] if home else r["away_xg"])
        if "home_shots_on_target" in sub.columns and pd.notna(r.get("home_shots_on_target" if home else "away_shots_on_target")):
            sot_vals.append(r["home_shots_on_target"] if home else r["away_shots_on_target"])
        if "home_shots" in sub.columns and pd.notna(r.get("home_shots" if home else "away_shots")):
            shots_vals.append(r["home_shots"] if home else r["away_shots"])
    goals = float(sub["gf"].mean())
    sot = maybe_mean(sot_vals)
    return {
        "team": team, "played": int(len(sub)),
        "goals_per_match": round(goals, 2),
        "xg_per_match": maybe_mean(xg_vals),
        "shots_per_match": maybe_mean(shots_vals),
        "shots_on_target_per_match": sot,
        "conversion_rate": round(goals / sot, 3) if sot else None,
        "scored_in_pct": round(float((sub["gf"] > 0).mean()), 3),
        "blanked_pct": round(float((sub["gf"] == 0).mean()), 3),
        "note": "xG/shots fields are None when the loaded data has no such columns (never estimated).",
    }
