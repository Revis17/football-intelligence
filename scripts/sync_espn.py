"""Sync CURRENT season data from ESPN's public API (no key required).

Per league: standings (team ids + crest URLs) -> upsert teams with real
ESPN crests; per-team schedules -> played matches (inserted with dedup)
and scoreless fixtures (upcoming). This keeps 2026-27 data current to
the latest played matches ESPN publishes, beyond the openfootball
snapshots. Names are canonicalised through TEAM_ALIASES.

Usage:
    python scripts/sync_espn.py                 # top leagues + UEFA cups
    python scripts/sync_espn.py --all           # every mapped league
    python scripts/sync_espn.py --leagues premier_league ucl
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from data_collection.espn_client import ESPN_LEAGUES, fetch_schedule, fetch_standings, parse_schedule, parse_standings  # noqa: E402
from data_collection.european_leagues import COMPETITIONS  # noqa: E402
from data_collection.preprocessing import TEAM_ALIASES, clean_matches  # noqa: E402
from database.db import insert_fixtures, insert_matches, save_sync_run, upsert_teams  # noqa: E402

DEFAULT_LEAGUES = ["premier_league", "la_liga", "bundesliga", "serie_a", "ligue_1",
                   "ucl", "uel", "uecl", "championship", "eredivisie", "primeira_liga"]
SEASON_YEAR = 2026


def sync_league(key: str, delay: float = 0.35) -> dict:
    slug = ESPN_LEAGUES[key]
    league_name = COMPETITIONS[key]["name"]
    payload = fetch_standings(slug, SEASON_YEAR)
    if not payload:
        return {"league": league_name, "status": "skipped (no standings)"}
    rows = parse_standings(payload)
    if not rows:
        return {"league": league_name, "status": "skipped (empty standings)"}
    team_records = []
    for r in rows:
        name = TEAM_ALIASES.get(r["name"], r["name"])
        team_records.append({
            "name": name, "short_name": r.get("short_name") or None,
            "country": COMPETITIONS[key]["country"], "league": league_name,
            "crest_url": r.get("crest_url"), "crest_source": "espn" if r.get("crest_url") else None,
        })
    team_stats = upsert_teams(team_records)
    matches_by_key: dict[tuple, dict] = {}
    fixtures_by_key: dict[tuple, dict] = {}
    for r in rows:
        time.sleep(delay)
        schedule = fetch_schedule(slug, r["team_id"], SEASON_YEAR)
        if not schedule:
            continue
        ms, fx = parse_schedule(schedule, league_name)
        for rec in ms:
            matches_by_key.setdefault((rec["date"], rec["home_team"], rec["away_team"]), rec)
        for rec in fx:
            fixtures_by_key.setdefault((rec["date"], rec["home_team"], rec["away_team"]), rec)
    match_stats = {"inserted": 0, "duplicates": 0}
    if matches_by_key:
        mdf = clean_matches(pd.DataFrame(matches_by_key.values()))
        match_stats = insert_matches(mdf)
    fixture_stats = {"inserted": 0, "duplicates": 0}
    if fixtures_by_key:
        fdf = pd.DataFrame(fixtures_by_key.values())
        fdf["home_team"] = fdf["home_team"].replace(TEAM_ALIASES)
        fdf["away_team"] = fdf["away_team"].replace(TEAM_ALIASES)
        fixture_stats = insert_fixtures(fdf)
    return {"league": league_name, "status": "ok", "teams": team_stats,
            "matches": match_stats, "fixtures": fixture_stats, "teams_fetched": len(rows)}


def main() -> int:
    ap = argparse.ArgumentParser(description="Sync current season from ESPN public API")
    ap.add_argument("--leagues", nargs="*", default=None, help="registry keys (default: top leagues + UEFA)")
    ap.add_argument("--all", action="store_true", help="every mapped ESPN league")
    ap.add_argument("--delay", type=float, default=0.35)
    args = ap.parse_args()
    keys = (list(ESPN_LEAGUES) if args.all else (args.leagues or DEFAULT_LEAGUES))
    details: dict = {}
    all_ok = True
    for key in keys:
        if key not in ESPN_LEAGUES:
            print(f"unknown ESPN league key: {key}")
            all_ok = False
            continue
        try:
            result = sync_league(key, delay=args.delay)
        except Exception as exc:
            result = {"league": COMPETITIONS[key]["name"], "status": f"failed: {exc}"}
            all_ok = False
        details[key] = result
        print(result)
    save_sync_run("espn", "success" if all_ok else "partial", details)
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
