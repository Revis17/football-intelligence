"""Form analysis: last-5 / last-10, venue splits, rest days, H2H."""
from __future__ import annotations

import pandas as pd


def team_matches(df: pd.DataFrame, team: str, n: int | None = None) -> pd.DataFrame:
    if df is None or len(df) == 0:
        return pd.DataFrame(columns=list(df.columns) if df is not None else [])
    sub = df[(df["home_team"] == team) | (df["away_team"] == team)].sort_values("date")
    return sub.tail(n) if n else sub


def _result(row, team) -> str:
    if row["home_team"] == team:
        return "W" if row["home_goals"] > row["away_goals"] else ("D" if row["home_goals"] == row["away_goals"] else "L")
    return "W" if row["away_goals"] > row["home_goals"] else ("D" if row["away_goals"] == row["home_goals"] else "L")


def recent_form(df: pd.DataFrame, team: str, n: int = 5) -> dict:
    sub = team_matches(df, team, n)
    if len(sub) == 0:
        return {"form": "", "points": 0, "goals_for": 0, "goals_against": 0, "n": 0}
    results = [_result(r, team) for _, r in sub.iterrows()]
    gf = sum(r["home_goals"] if r["home_team"] == team else r["away_goals"] for _, r in sub.iterrows())
    ga = sum(r["away_goals"] if r["home_team"] == team else r["home_goals"] for _, r in sub.iterrows())
    pts = sum(3 if x == "W" else (1 if x == "D" else 0) for x in results)
    return {"form": "".join(results), "points": pts, "goals_for": int(gf),
            "goals_against": int(ga), "n": int(len(sub))}


def venue_split(df: pd.DataFrame, team: str, venue: str) -> dict:
    if df is None or len(df) == 0:
        return {"played": 0}
    sub = df[df["home_team"] == team] if venue == "home" else df[df["away_team"] == team]
    if len(sub) == 0:
        return {"played": 0, "w": 0, "d": 0, "l": 0, "gf_avg": 0.0, "ga_avg": 0.0, "pts_per_game": 0.0}
    if venue == "home":
        w = int((sub["home_goals"] > sub["away_goals"]).sum()); d = int((sub["home_goals"] == sub["away_goals"]).sum())
        gf, ga = sub["home_goals"], sub["away_goals"]
    else:
        w = int((sub["away_goals"] > sub["home_goals"]).sum()); d = int((sub["away_goals"] == sub["home_goals"]).sum())
        gf, ga = sub["away_goals"], sub["home_goals"]
    l = len(sub) - w - d
    return {"played": int(len(sub)), "w": w, "d": d, "l": l,
            "gf_avg": float(gf.mean()), "ga_avg": float(ga.mean()),
            "pts_per_game": float((3 * w + d) / max(len(sub), 1))}


def rest_days(df: pd.DataFrame, team: str, reference=None) -> float | None:
    sub = team_matches(df, team, 1)
    if len(sub) == 0:
        return None
    last = pd.to_datetime(sub.iloc[-1]["date"])
    ref = pd.to_datetime(reference) if reference is not None else pd.Timestamp.now()
    return float((ref - last).days)


def schedule_congestion(df: pd.DataFrame, team: str, reference=None, window_days: int = 14) -> int:
    """Matches in previous `window_days` (congestion indicator)."""
    sub = team_matches(df, team)
    if len(sub) == 0:
        return 0
    ref = pd.to_datetime(reference) if reference is not None else sub["date"].max()
    return int(((ref - sub["date"]).dt.days >= 0).sum() and ((ref - sub["date"]).dt.days <= window_days).sum())


def head_to_head(df: pd.DataFrame, home_team: str, away_team: str) -> dict:
    if df is None or len(df) == 0:
        return {"played": 0}
    sub = df[((df["home_team"] == home_team) & (df["away_team"] == away_team)) |
             ((df["home_team"] == away_team) & (df["away_team"] == home_team))].sort_values("date")
    if len(sub) == 0:
        return {"played": 0}
    home_wins = away_wins = draws = 0
    for _, r in sub.iterrows():
        if r["home_goals"] == r["away_goals"]:
            draws += 1
        elif (r["home_goals"] > r["away_goals"]) == (r["home_team"] == home_team):
            home_wins += 1
        else:
            away_wins += 1
    return {"played": int(len(sub)), "home_team_wins": home_wins, "draws": draws,
            "away_team_wins": away_wins,
            "avg_goals": float((sub["home_goals"] + sub["away_goals"]).mean()),
            "note": "H2H is reported for context; current form/strength dominate the model."}
