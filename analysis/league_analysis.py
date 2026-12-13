"""League-level aggregates and a simple league table (3/1/0)."""
from __future__ import annotations

import pandas as pd


def league_summary(df: pd.DataFrame) -> dict:
    if df is None or len(df) == 0:
        return {"matches": 0}
    total_goals = int(df["home_goals"].sum() + df["away_goals"].sum())
    return {
        "matches": int(len(df)),
        "home_win_pct": float((df["home_goals"] > df["away_goals"]).mean()),
        "draw_pct": float((df["home_goals"] == df["away_goals"]).mean()),
        "away_win_pct": float((df["home_goals"] < df["away_goals"]).mean()),
        "avg_home_goals": float(df["home_goals"].mean()),
        "avg_away_goals": float(df["away_goals"].mean()),
        "avg_total_goals": total_goals / len(df),
        "btts_pct": float(((df["home_goals"] > 0) & (df["away_goals"] > 0)).mean()),
        "over25_pct": float(((df["home_goals"] + df["away_goals"]) > 2.5).mean()),
    }


def league_table(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or len(df) == 0:
        return pd.DataFrame(columns=["team", "P", "W", "D", "L", "GF", "GA", "GD", "Pts"])
    rows: dict[str, dict] = {}
    def ensure(t):
        return rows.setdefault(t, {"team": t, "P": 0, "W": 0, "D": 0, "L": 0, "GF": 0, "GA": 0, "Pts": 0})
    for _, r in df.iterrows():
        h, a = ensure(str(r["home_team"])), ensure(str(r["away_team"]))
        h["P"] += 1; a["P"] += 1
        h["GF"] += int(r["home_goals"]); h["GA"] += int(r["away_goals"])
        a["GF"] += int(r["away_goals"]); a["GA"] += int(r["home_goals"])
        if r["home_goals"] > r["away_goals"]:
            h["W"] += 1; h["Pts"] += 3; a["L"] += 1
        elif r["away_goals"] > r["home_goals"]:
            a["W"] += 1; a["Pts"] += 3; h["L"] += 1
        else:
            h["D"] += 1; a["D"] += 1; h["Pts"] += 1; a["Pts"] += 1
    table = pd.DataFrame(rows.values())
    table["GD"] = table["GF"] - table["GA"]
    return table.sort_values(["Pts", "GD", "GF"], ascending=False).reset_index(drop=True)
