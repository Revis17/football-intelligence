"""Cleaning / deduplication shared by importers and the UI."""
from __future__ import annotations

import pandas as pd


def clean_matches(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or len(df) == 0:
        return df
    d = df.copy()
    if "league" in d.columns:
        from data_collection.european_leagues import normalize_league
        d["league"] = d["league"].apply(normalize_league)
    d["date"] = pd.to_datetime(d["date"], errors="coerce")
    d = d.dropna(subset=["date", "home_team", "away_team", "home_goals", "away_goals"])
    d["home_team"] = d["home_team"].astype(str).str.strip()
    d["away_team"] = d["away_team"].astype(str).str.strip()
    d = d[d["home_team"].str.lower() != d["away_team"].str.lower()]
    d["home_goals"] = d["home_goals"].astype(int)
    d["away_goals"] = d["away_goals"].astype(int)
    # Impossible half-time values (HT > FT) are source errors: treat the HT
    # value as missing rather than inventing a correction. Full-time stands.
    for ht_col, ft_col in [("home_ht_goals", "home_goals"), ("away_ht_goals", "away_goals")]:
        if ht_col in d.columns:
            d[ht_col] = pd.to_numeric(d[ht_col], errors="coerce")
            d.loc[d[ht_col] > d[ft_col], ht_col] = pd.NA
    d = d.sort_values("date").drop_duplicates(
        subset=["date", "home_team", "away_team", "league"], keep="first")
    return d.reset_index(drop=True)


def team_list(df: pd.DataFrame) -> list[str]:
    if df is None or len(df) == 0:
        return []
    return sorted(set(df["home_team"].astype(str)) | set(df["away_team"].astype(str)))


def league_list(df: pd.DataFrame) -> list[str]:
    if df is None or len(df) == 0 or "league" not in df.columns:
        return []
    return sorted(df["league"].astype(str).unique())
