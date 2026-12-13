"""xG-based expected-goals model.

Uses xG/xGA *only when present in the data*. If coverage is missing or
thin, `coverage()` reports it and the caller falls back to goals — xG
values are never fabricated here.
"""
from __future__ import annotations

import pandas as pd

from models.strength import estimate_lambdas


def xg_coverage(df: pd.DataFrame) -> dict:
    if df is None or len(df) == 0:
        return {"available": False, "coverage": 0.0, "n": 0}
    cols = [c for c in ["home_xg", "away_xg", "home_xga", "away_xga"] if c in df.columns]
    if len(cols) < 4:
        return {"available": False, "coverage": 0.0, "n": 0, "missing_columns": [c for c in ["home_xg", "away_xg", "home_xga", "away_xga"] if c not in df.columns]}
    cov = df[cols].notna().all(axis=1).mean()
    return {"available": bool(cov >= 0.5), "coverage": float(cov), "n": int(len(df))}


def estimate_lambdas_xg(df: pd.DataFrame, home_team: str, away_team: str, reference=None,
                        half_life_days: float = 365.0) -> dict:
    """Like strength.estimate_lambdas but on xG/xGA when coverage allows."""
    cov = xg_coverage(df)
    if not cov["available"]:
        result = estimate_lambdas(df, home_team, away_team, reference, half_life_days, use_xg=False)
        result["source"] = "goals_fallback_xg_unavailable"
        result["xg_coverage"] = cov
        return result
    result = estimate_lambdas(df, home_team, away_team, reference, half_life_days, use_xg=True)
    result["xg_coverage"] = cov
    return result
