"""Cleaning / deduplication shared by importers and the UI."""
from __future__ import annotations

import pandas as pd

# Same-club name variants across provider files/seasons -> canonical name.
# (Discovered by token-skeleton clustering of the imported team names;
# applied on every import so history stays merged per club.)
TEAM_ALIASES = {'St. Pauli': 'FC St. Pauli', 'FC Blau Weiß Linz': 'Blau-Weiß Linz', 'Sturm Graz': 'SK Sturm Graz', '1.FC Slovácko': '1. FC Slovácko', 'Slavia Praha': 'SK Slavia Praha', 'Burnley': 'Burnley FC', 'Leeds United': 'Leeds United FC', 'Sunderland AFC': 'Sunderland', 'West Ham United': 'West Ham United FC', 'Wolverhampton Wanderers': 'Wolverhampton Wanderers FC', 'Barcelona': 'FC Barcelona', 'Real Valladolid': 'Real Valladolid CF', 'Sevilla': 'Sevilla FC', 'Villarreal': 'Villarreal CF', 'AS Monaco': 'AS Monaco FC', 'Paris Saint-Germain': 'Paris Saint-Germain FC', 'Bournemouth': 'AFC Bournemouth', 'Arsenal': 'Arsenal FC', 'Aston Villa': 'Aston Villa FC', 'Brentford': 'Brentford FC', 'Brighton & Hove Albion': 'Brighton & Hove Albion FC', 'Crystal Palace': 'Crystal Palace FC', 'Everton': 'Everton FC', 'Fulham': 'Fulham FC', 'Liverpool': 'Liverpool FC', 'Manchester City': 'Manchester City FC', 'Manchester United': 'Manchester United FC', 'Newcastle United': 'Newcastle United FC', 'Nottingham Forest': 'Nottingham Forest FC', 'Tottenham Hotspur': 'Tottenham Hotspur FC', 'Aberdeen': 'Aberdeen FC', 'Celtic': 'Celtic FC', 'Dundee': 'Dundee FC', 'Falkirk': 'Falkirk FC', 'Hibernian': 'Hibernian FC', 'Kilmarnock': 'Kilmarnock FC', 'Motherwell': 'Motherwell FC', 'Rangers': 'Rangers FC', 'St. Mirren': 'St. Mirren FC', 'Crvena Zvezda': 'FK Crvena Zvezda', 'Hellas Verona': 'Hellas Verona FC', 'Pisa': 'Pisa SC', 'Torino': 'Torino FC', 'Lugano': 'FC Lugano', 'Galatasaray SK': 'Galatasaray', 'Shakhtar Donetsk': 'FK Shakhtar Donetsk', 'Alverca': 'FC Alverca', 'Gil Vicente': 'Gil Vicente FC', 'Rio Ave': 'Rio Ave FC', 'Blackburn Rovers': 'Blackburn Rovers FC', 'Bolton Wanderers FC': 'Bolton Wanderers', 'Preston North End': 'Preston North End FC', 'Bristol City': 'Bristol City FC', 'Millwall': 'Millwall FC', 'Charlton Athletic': 'Charlton Athletic FC', 'Derby County': 'Derby County FC', 'Middlesbrough': 'Middlesbrough FC', 'Lincoln City FC': 'Lincoln City', 'Norwich City': 'Norwich City FC', 'West Bromwich Albion': 'West Bromwich Albion FC', 'Portsmouth': 'Portsmouth FC', 'Queens Park Rangers': 'Queens Park Rangers FC', 'Sheffield United': 'Sheffield United FC', 'Birmingham City': 'Birmingham City FC', 'Stoke City': 'Stoke City FC', 'Swansea City': 'Swansea City AFC', 'Arouca': 'FC Arouca', 'Moreirense': 'Moreirense FC', 'Watford': 'Watford FC', 'Southampton': 'Southampton FC', 'Cardiff City': 'Cardiff City FC', 'Wrexham': 'Wrexham AFC', 'Coventry City': 'Coventry City FC', 'Heerenveen': 'SC Heerenveen', 'Hull City': 'Hull City AFC', 'Ipswich Town': 'Ipswich Town FC', 'Elche': 'Elche CF', 'Chelsea': 'Chelsea FC', 'Venezia': 'Venezia FC', 'Académico de Viseu FC': 'Académico de Viseu', 'Schalke 04': 'FC Schalke 04', 'Real Madrid': 'Real Madrid CF', 'Málaga': 'Málaga CF', 'Juventus': 'Juventus FC', 'Valencia': 'Valencia CF', 'Lorient': 'FC Lorient', 'Toulouse': 'Toulouse FC', 'Le Mans': 'Le Mans FC', 'Getafe': 'Getafe CF'}


def clean_matches(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or len(df) == 0:
        return df
    d = df.copy()
    if "league" in d.columns:
        from data_collection.european_leagues import normalize_league
        d["league"] = d["league"].apply(normalize_league)
    d["date"] = pd.to_datetime(d["date"], errors="coerce")
    d = d.dropna(subset=["date", "home_team", "away_team", "home_goals", "away_goals"])
    d["home_team"] = d["home_team"].astype(str).str.strip().replace(TEAM_ALIASES)
    d["away_team"] = d["away_team"].astype(str).str.strip().replace(TEAM_ALIASES)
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
