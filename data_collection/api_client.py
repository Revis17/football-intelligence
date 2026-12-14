"""External API client (football-data.org v4 shape) with timeout + retry.

API key comes from the FOOTBALL_DATA_API_KEY environment variable /
.env file only — never hard-coded. Without a key the client returns an
empty frame and a clear warning instead of fabricating data.
"""
from __future__ import annotations

import logging
import os
import time

import pandas as pd
import requests

log = logging.getLogger(__name__)


def _get_with_retry(url: str, headers: dict, timeout: float = 10.0, retries: int = 3) -> requests.Response:
    last_exc = None
    for attempt in range(retries):
        try:
            resp = requests.get(url, headers=headers, timeout=timeout)
            if resp.status_code == 429:
                time.sleep(2 ** attempt)
                continue
            resp.raise_for_status()
            return resp
        except requests.RequestException as exc:
            last_exc = exc
            time.sleep(1.5 ** attempt)
    raise RuntimeError(f"API request failed after {retries} attempts: {url}") from last_exc


def fetch_matches_v4(competition: str = "PL", season: int | None = None,
                     base_url: str = "https://api.football-data.org/v4") -> pd.DataFrame:
    """Fetch finished matches. Returns empty DataFrame if no API key set."""
    if base_url.startswith("http://") and "localhost" not in base_url and "127.0.0.1" not in base_url:
        raise ValueError("Refusing plain-HTTP API base URL (API key would be sent unencrypted). Use https://.")
    key = os.environ.get("FOOTBALL_DATA_API_KEY", "")
    if not key:
        log.warning("FOOTBALL_DATA_API_KEY not set — returning no data (nothing fabricated).")
        return pd.DataFrame(columns=["date", "league", "home_team", "away_team", "home_goals", "away_goals"])
    url = f"{base_url}/competitions/{competition}/matches"
    params = {"status": "FINISHED"}
    if season:
        params["season"] = season
    resp = _get_with_retry(url, headers={"X-Auth-Token": key})
    payload = resp.json()
    rows = []
    for m in payload.get("matches", []):
        score = m.get("score", {}).get("fullTime", {})
        if score.get("home") is None or score.get("away") is None:
            continue
        rows.append({
            "date": m.get("utcDate"),
            "league": competition,
            "home_team": m["homeTeam"]["name"],
            "away_team": m["awayTeam"]["name"],
            "home_goals": score["home"], "away_goals": score["away"],
            "data_source": "football-data.org",
        })
    df = pd.DataFrame(rows)
    if len(df):
        df["date"] = pd.to_datetime(df["date"])
    return df


def fetch_competition(key_or_name: str, season: int | None = None) -> pd.DataFrame:
    """Fetch a registered European competition (UCL/UEL/UECL/top leagues...)
    by registry key (`ucl`), display name, or API code (`CL`).
    Raises ValueError if the competition has no registered API code."""
    from data_collection.european_leagues import get_competition
    entry = get_competition(key_or_name)
    if entry is None:
        raise ValueError(f"Unknown competition: {key_or_name!r}")
    if not entry.get("api_code"):
        raise ValueError(
            f"{entry['name']} has no registered football-data.org API code; "
            "download its CSV from football-data.co.uk (country page) and import it instead.")
    df = fetch_matches_v4(competition=entry["api_code"], season=season)
    if len(df):
        df["league"] = entry["name"]  # proper display name, not the API code
    return df


def fetch_teams(competition_code: str, season: int | None = None,
                base_url: str = "https://api.football-data.org/v4") -> list[dict]:
    """Teams for a competition from football-data.org (includes crest URLs
    and club colours when the provider supplies them).
    Returns [] when no API key is configured — crests are never invented."""
    if base_url.startswith("http://") and "localhost" not in base_url and "127.0.0.1" not in base_url:
        raise ValueError("Refusing plain-HTTP API base URL (API key would be sent unencrypted). Use https://.")
    key = os.environ.get("FOOTBALL_DATA_API_KEY", "")
    if not key:
        log.warning("FOOTBALL_DATA_API_KEY not set — returning no teams (nothing fabricated).")
        return []
    url = f"{base_url}/competitions/{competition_code}/teams"
    params = {"season": season} if season else {}
    resp = _get_with_retry(url, headers={"X-Auth-Token": key})
    payload = resp.json()
    teams = []
    for t in payload.get("teams", []):
        teams.append({
            "name": t.get("name") or t.get("shortName") or "",
            "short_name": t.get("shortName") or t.get("tla") or "",
            "crest_url": t.get("crest") or None,
            "primary_color": t.get("clubColors") or None,
            "stadium": t.get("venue") or None,
            "website": t.get("website") or None,
            "country": (t.get("area") or {}).get("name"),
        })
    return [t for t in teams if t["name"]]


def fetch_odds_placeholder() -> dict:
    """Odds require a separate authorised provider + key. Returns guidance
    rather than inventing odds."""
    return {"available": False,
            "message": "No odds API key configured (set ODDS_API_KEY). Use manual odds entry in the UI."}
