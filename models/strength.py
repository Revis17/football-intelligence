"""Time-weighted attack / defence strength estimation shared by all models.

No data is invented: if a team has no relevant matches, league averages
are returned and the caller must flag low data reliability.
"""
from __future__ import annotations

import math
from datetime import datetime

import numpy as np
import pandas as pd


def _weights(dates: pd.Series, reference: datetime | None, half_life_days: float) -> np.ndarray:
    dates = pd.to_datetime(pd.Series(list(dates)))
    if reference is None:
        reference = dates.max()
    days = (pd.to_datetime(reference) - dates).dt.days.values.astype(float)
    days = np.clip(days, 0, None)
    return 0.5 ** (days / half_life_days) if half_life_days and half_life_days > 0 else np.ones_like(days)


def weighted_mean(values: np.ndarray, weights: np.ndarray) -> float:
    w = np.asarray(weights, dtype=float)
    v = np.asarray(values, dtype=float)
    if w.sum() == 0 or len(v) == 0:
        return float("nan")
    return float(np.average(v, weights=w))


def league_averages(df: pd.DataFrame) -> tuple[float, float]:
    """(avg home goals, avg away goals). Falls back to 1.35/1.10 constants
    only as documented priors when the league has no data at all."""
    if df is None or len(df) == 0:
        return 1.35, 1.10
    return float(df["home_goals"].mean()), float(df["away_goals"].mean())


def team_splits(df: pd.DataFrame, team: str, venue: str, reference=None,
                half_life_days: float = 365.0, use_xg: bool = False) -> dict:
    """Weighted scored/conceded (or xG/xGA) for a team at a venue.

    venue: 'home' (team was home) or 'away' (team was away).
    Returns dict with n, scored, conceded (NaN if no matches).
    """
    if df is None or len(df) == 0:
        return {"n": 0, "scored": float("nan"), "conceded": float("nan")}
    if venue == "home":
        sub = df[df["home_team"] == team]
        g_for, g_against = "home_goals", "away_goals"
        x_for, x_against = "home_xg", "away_xga"
    else:
        sub = df[df["away_team"] == team]
        g_for, g_against = "away_goals", "home_goals"
        x_for, x_against = "away_xg", "home_xga"
    if len(sub) == 0:
        return {"n": 0, "scored": float("nan"), "conceded": float("nan")}
    w = _weights(sub["date"], reference, half_life_days)
    if use_xg and x_for in sub.columns and sub[x_for].notna().sum() >= 3:
        scored = weighted_mean(sub[x_for].values, w)
        conceded = weighted_mean(sub[x_against].values, w)
        return {"n": int(len(sub)), "scored": scored, "conceded": conceded, "source": "xg"}
    scored = weighted_mean(sub[g_for].values, w)
    conceded = weighted_mean(sub[g_against].values, w)
    return {"n": int(len(sub)), "scored": scored, "conceded": conceded, "source": "goals"}


def estimate_lambdas(df: pd.DataFrame, home_team: str, away_team: str,
                     reference=None, half_life_days: float = 365.0,
                     use_xg: bool = False) -> dict:
    """League-relative expected goals for a fixture.

    lam_home = home_attack * away_defence_conceded
             = scored_home(team) * (conceded_away(opp) / league_home_avg)
    Symmetrically for lam_away. Missing splits fall back to league avg
    and are reported in `n_home`, `n_away` / `reliability` so callers
    never silently treat a prior as real data.
    """
    lh, la = league_averages(df)
    h = team_splits(df, home_team, "home", reference, half_life_days, use_xg)
    a = team_splits(df, away_team, "away", reference, half_life_days, use_xg)
    # overall splits as shrinkage fallback when venue split is thin
    h_all_for = team_splits(df, home_team, "away", reference, half_life_days, use_xg)
    a_all_for = team_splits(df, away_team, "home", reference, half_life_days, use_xg)

    def pick(split, fallback, league_avg):
        if split["n"] >= 1 and not math.isnan(split["scored"]):
            return split["scored"], split["n"]
        if fallback["n"] >= 1 and not math.isnan(fallback["scored"]):
            return fallback["scored"], fallback["n"]
        return league_avg, 0

    home_scored, n_h = pick(h, h_all_for, lh)
    away_scored, n_a = pick(a, a_all_for, la)
    home_conc, _ = pick({**h, "scored": h["conceded"]}, {**h_all_for, "scored": h_all_for["conceded"]}, la)
    away_conc, _ = pick({**a, "scored": a["conceded"]}, {**a_all_for, "scored": a_all_for["conceded"]}, lh)

    lam_home = home_scored * (away_conc / lh) if lh > 0 else home_scored
    lam_away = away_scored * (home_conc / la) if la > 0 else away_scored
    lam_home = float(np.clip(lam_home, 0.05, 5.0))
    lam_away = float(np.clip(lam_away, 0.05, 5.0))
    return {
        "lambda_home": lam_home, "lambda_away": lam_away,
        "league_home_avg": lh, "league_away_avg": la,
        "n_home": int(n_h), "n_away": int(n_a),
        "source": h.get("source", "goals") if h["n"] else "league_prior",
    }
