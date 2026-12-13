"""CSV importer with flexible column aliases. Unknown/missing optional
columns become NaN — never invented statistics."""
from __future__ import annotations

import logging
import re

import pandas as pd

log = logging.getLogger(__name__)

ALIASES = {
    "date": ["date", "match_date", "datetime"],
    "league": ["league", "competition", "division", "div"],
    "home_team": ["home_team", "home", "team_home", "ht"],
    "away_team": ["away_team", "away", "team_away", "at"],
    "home_goals": ["home_goals", "hg", "fthg", "home_score", "goals_home"],
    "away_goals": ["away_goals", "ag", "ftag", "away_score", "goals_away"],
    "home_ht_goals": ["home_ht_goals", "hthg", "ht_home_goals"],
    "away_ht_goals": ["away_ht_goals", "htag", "ht_away_goals"],
    "home_xg": ["home_xg", "hxg"],
    "away_xg": ["away_xg", "axg"],
    "home_xga": ["home_xga", "hxga"],
    "away_xga": ["away_xga", "axga"],
    "home_shots": ["home_shots", "hs"],
    "away_shots": ["away_shots", "as"],
    "home_shots_on_target": ["home_shots_on_target", "hst"],
    "away_shots_on_target": ["away_shots_on_target", "ast"],
    "home_possession": ["home_possession", "poss_home"],
    "away_possession": ["away_possession", "poss_away"],
    "home_corners": ["home_corners", "hc"],
    "away_corners": ["away_corners", "ac"],
    "home_yellow": ["home_yellow", "hy"],
    "away_yellow": ["away_yellow", "ay"],
    "home_red": ["home_red", "hr"],
    "away_red": ["away_red", "ar"],
    "is_synthetic": ["is_synthetic", "synthetic"],
    "data_source": ["data_source", "source"],
}
REQUIRED = ["date", "home_team", "away_team", "home_goals", "away_goals"]
OPTIONAL_NUMERIC = [k for k in ALIASES if k not in REQUIRED and k not in ("league", "home_team", "away_team", "date", "is_synthetic", "data_source")]


def import_csv(path_or_buffer) -> pd.DataFrame:
    raw = pd.read_csv(path_or_buffer)
    raw.columns = [str(c).strip().lower() for c in raw.columns]
    rename = {}
    for canonical, aliases in ALIASES.items():
        for a in aliases:
            if a in raw.columns and canonical not in raw.columns:
                rename[a] = canonical
                break
    df = raw.rename(columns=rename)
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"CSV is missing required columns (after alias mapping): {missing}. "
                         f"Found: {list(df.columns)}")
    if "league" not in df.columns:
        df["league"] = "Unknown"
    # Format-aware parsing: ISO (YYYY-MM-DD) must NOT use dayfirst (strict
    # pandas format inference mis-parses it as %Y-%d-%m and crashes on
    # single-digit days); European slash dates are DD/MM/YYYY.
    sample = str(df["date"].dropna().iloc[0]) if df["date"].notna().any() else ""
    if re.match(r"^\d{4}-\d{2}-\d{2}", sample):
        df["date"] = pd.to_datetime(df["date"], errors="raise", format="ISO8601")
    else:
        df["date"] = pd.to_datetime(df["date"], errors="raise", dayfirst=True, format="mixed")
    for c in ["home_goals", "away_goals"] + OPTIONAL_NUMERIC:
        if c not in df.columns:
            df[c] = pd.NA
        else:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    if "is_synthetic" not in df.columns:
        df["is_synthetic"] = False
    else:
        df["is_synthetic"] = df["is_synthetic"].astype(str).str.lower().isin(["true", "1", "yes", "t"])
    if "data_source" not in df.columns:
        df["data_source"] = "csv_import"
    df["home_team"] = df["home_team"].astype(str).str.strip()
    df["away_team"] = df["away_team"].astype(str).str.strip()
    df = df.dropna(subset=["home_goals", "away_goals", "home_team", "away_team"])
    df["home_goals"] = df["home_goals"].astype(int)
    df["away_goals"] = df["away_goals"].astype(int)
    df = df.sort_values("date").reset_index(drop=True)
    log.info("Imported %d matches from CSV", len(df))
    return df
