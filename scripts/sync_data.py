"""Data synchronization service.

Sources:
- local: rebuild competitions + teams registries from already-imported
  matches (no network, always available). Team crests stay empty unless a
  provider previously supplied them (they are never invented locally).
- api:   fetch teams (incl. crest URLs) and matches from football-data.org
  for one registered competition. Requires FOOTBALL_DATA_API_KEY in .env.

Usage:
    python scripts/sync_data.py                      # local rebuild
    python scripts/sync_data.py --source api --competition ucl
    python scripts/sync_data.py --schedule-minutes 1440   # loop (daily)

Every run records a sync_runs row (status page in the premium app reads it).
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
except Exception:
    pass

from data_collection.european_leagues import COMPETITIONS  # noqa: E402
from data_collection.providers import FootballDataOrgProvider, LocalDatabaseProvider, derive_short_name  # noqa: E402
from data_collection.preprocessing import clean_matches  # noqa: E402
from database.db import (  # noqa: E402
    insert_matches, load_matches, save_sync_run, upsert_competitions, upsert_teams,
)


def _season_label(max_date, league_name: str) -> str | None:
    if max_date is None:
        return None
    import pandas as pd
    maxd = pd.Timestamp(max_date)
    if league_name in {"Eliteserien", "Allsvenskan"}:
        return str(maxd.year)
    y = maxd.year if maxd.month >= 8 else maxd.year - 1
    return f"{y}/{str(y + 1)[-2:]}"


def sync_local() -> dict:
    df = load_matches()
    details: dict = {"matches_in_db": int(len(df))}
    # competitions from the registry (all 31, with live season labels)
    comp_records = []
    max_by_league = {}
    if len(df) and "league" in df.columns:
        max_by_league = df.groupby(df["league"].astype(str))["date"].max().to_dict()
    for key, e in COMPETITIONS.items():
        comp_records.append({
            "key": key, "name": e["name"], "country": e["country"], "continent": "Europe",
            "type": "cup" if e["category"] == "europe_cup" else "league",
            "logo_url": None, "logo_source": None,
            "current_season": _season_label(max_by_league.get(e["name"]), e["name"]),
            "api_code": e.get("api_code"), "div_code": e.get("div_code"),
        })
    details["competitions"] = upsert_competitions(comp_records)
    # teams derived from imported matches (+ generated short names only)
    provider = LocalDatabaseProvider()
    team_records = []
    for rec in provider.derived_teams(df):
        rec = dict(rec)
        if not rec.get("short_name"):
            rec["short_name"] = derive_short_name(rec["name"])
        team_records.append(rec)
    details["teams"] = upsert_teams(team_records) if team_records else {"inserted": 0, "updated": 0}
    details["providers"] = [p["name"] for p in _health()]
    save_sync_run("local", "success", details)
    return details


def _health():
    from data_collection.providers import all_providers_health
    return all_providers_health()


def sync_api(competition_key: str) -> dict:
    provider = FootballDataOrgProvider()
    health = provider.health()
    if not health.available:
        details = {"competition": competition_key, "error": health.detail}
        save_sync_run("football-data.org", "failed", details)
        return details
    teams = provider.fetch_teams(competition_key)
    entry = COMPETITIONS.get(competition_key, {})
    for t in teams:
        t["league"] = entry.get("name")
        t["crest_source"] = "football-data.org" if t.get("crest_url") else None
    team_stats = upsert_teams(teams) if teams else {"inserted": 0, "updated": 0}
    matches_stats = {"inserted": 0, "duplicates": 0}
    try:
        df = provider.fetch_matches(competition_key)
        if df is not None and len(df):
            matches_stats = insert_matches(clean_matches(df))
    except Exception as exc:
        details = {"competition": competition_key, "teams": team_stats,
                   "error": f"matches fetch failed: {exc}"}
        save_sync_run("football-data.org", "partial", details)
        return details
    details = {"competition": competition_key, "teams": team_stats, "matches": matches_stats}
    save_sync_run("football-data.org", "success", details)
    return details


def main() -> int:
    ap = argparse.ArgumentParser(description="Football data synchronization")
    ap.add_argument("--source", choices=["local", "api"], default="local")
    ap.add_argument("--competition", default="ucl", help="registry key for --source api")
    ap.add_argument("--schedule-minutes", type=int, default=0,
                    help="if >0, repeat every N minutes (Ctrl+C to stop)")
    args = ap.parse_args()
    while True:
        try:
            details = sync_local() if args.source == "local" else sync_api(args.competition)
            print("sync:", details)
        except Exception as exc:
            print("sync failed:", exc)
            try:
                save_sync_run(args.source, "failed", {"error": str(exc)})
            except Exception:
                pass
        if not args.schedule_minutes:
            return 0
        time.sleep(args.schedule_minutes * 60)


if __name__ == "__main__":
    raise SystemExit(main())
