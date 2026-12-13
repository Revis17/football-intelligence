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


def fetch_odds_placeholder() -> dict:
    """Odds require a separate authorised provider + key. Returns guidance
    rather than inventing odds."""
    return {"available": False,
            "message": "No odds API key configured (set ODDS_API_KEY). Use manual odds entry in the UI."}
