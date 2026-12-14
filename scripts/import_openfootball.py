"""Import REAL historical results from openfootball (public domain data).

Source: https://github.com/openfootball/{repo} — free open public-domain
football data (football.txt format). Downloads per-season text files for
UCL/UEL/UECL, top-5 leagues and other European leagues, parses dated
rounds with full-time + half-time scores, and inserts into the local
SQLite database (deduplicated; data_source='openfootball').

Usage (from project root):
    python scripts/import_openfootball.py                 # all mapped competitions, 3 seasons
    python scripts/import_openfootball.py --competitions ucl premier_league
    python scripts/import_openfootball.py --seasons 2024-25 2025-26

Note: club names use each repo's own naming (e.g. 'Manchester United FC');
country-code suffixes like '(ENG)' are stripped during parsing.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from data_collection.european_leagues import COMPETITIONS  # noqa: E402
from data_collection.preprocessing import clean_matches  # noqa: E402
from database.db import insert_fixtures, insert_matches, load_matches  # noqa: E402

RAW_BASE = "https://raw.githubusercontent.com/openfootball/{repo}/master/{path}"
STD_SEASONS = ["2023-24", "2024-25", "2025-26", "2026-27"]
CAL_SEASONS = ["2023", "2024", "2025", "2026"]  # calendar-year leagues (Norway, Sweden)

# registry key -> (openfootball repo, path template with {season}, seasons)
REPO_MAP: dict[str, tuple[str, str, list[str]]] = {
    "ucl": ("champions-league", "{s}/cl.txt", STD_SEASONS),
    "uel": ("champions-league", "{s}/el.txt", STD_SEASONS),
    "uecl": ("champions-league", "{s}/conf.txt", STD_SEASONS),
    "premier_league": ("england", "{s}/1-premierleague.txt", STD_SEASONS),
    "championship": ("england", "{s}/2-championship.txt", STD_SEASONS),
    "la_liga": ("espana", "{s}/1-liga.txt", STD_SEASONS),
    "la_liga_2": ("espana", "{s}/2-liga2.txt", STD_SEASONS),
    "bundesliga": ("deutschland", "{s}/1-bundesliga.txt", STD_SEASONS),
    "bundesliga_2": ("deutschland", "{s}/2-bundesliga2.txt", STD_SEASONS),
    "serie_a": ("italy", "{s}/1-seriea.txt", STD_SEASONS),
    "serie_b": ("italy", "{s}/2-serieb.txt", STD_SEASONS),
    "ligue_1": ("europe", "france/{s}_fr1.txt", STD_SEASONS),
    "ligue_2": ("europe", "france/{s}_fr2.txt", STD_SEASONS),
    "eredivisie": ("europe", "netherlands/{s}_nl1.txt", STD_SEASONS),
    "primeira_liga": ("europe", "portugal/{s}_pt1.txt", STD_SEASONS),
    "belgian_pro_league": ("belgium", "{s}/be1.txt", STD_SEASONS),
    "scottish_premiership": ("europe", "scotland/{s}_sco1.txt", STD_SEASONS),
    "super_lig": ("europe", "turkey/{s}_tr1.txt", STD_SEASONS),
    "greek_super_league": ("europe", "greece/{s}_gr1.txt", STD_SEASONS),
    "austrian_bundesliga": ("austria", "{s}/1-bundesliga.txt", STD_SEASONS),
    "danish_superliga": ("europe", "denmark/{s}_dk1.txt", STD_SEASONS),
    "polish_ekstraklasa": ("europe", "poland/{s}_pl1.txt", STD_SEASONS),
    "romanian_liga1": ("europe", "romania/{s}_ro1.txt", STD_SEASONS),
    "swiss_super_league": ("europe", "switzerland/{s}_ch1.txt", STD_SEASONS),
    "czech_first_league": ("europe", "czech-republic/{s}_cz1.txt", STD_SEASONS),
    "croatian_hnl": ("europe", "croatia/{s}_hr1.txt", STD_SEASONS),
    "serbian_superliga": ("europe", "serbia/{s}_rs1.txt", STD_SEASONS),
    "ukrainian_premier_league": ("europe", "ukraine/{s}_ua1.txt", STD_SEASONS),
    "norwegian_eliteserien": ("europe", "norway/{s}_no1.txt", CAL_SEASONS),
    "swedish_allsvenskan": ("europe", "sweden/{s}_se1.txt", CAL_SEASONS),
}

MONTHS = {m: i + 1 for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])}

DATE_RE = re.compile(
    r"^\s*(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+([A-Z][a-z]{2})\s+(\d{1,2})(?:\s+(\d{4}))?\s*$")
# Format A (e.g. 2024-25 files):  18:45  Home (ENG)  v  Away (ENG)   0-3 (0-2)
MATCH_RE = re.compile(
    r"^\s+(?:\d{1,2}:\d{2}\s+)?(.+?)\s+v\s+(.+?)\s+(\d+)-(\d+)(?:\s*\((\d+)-(\d+)\))?")
# Format B (e.g. 2023-24 & 2025-26 files):  20:00  Home   0-3 (0-2)  Away
MATCH_RE_B = re.compile(
    r"^\s+(?:\d{1,2}:\d{2}\s+)?(.+?)\s{2,}(\d+)-(\d+)(?:\s*\((\d+)-(\d+)\))?\s+(.+?)\s*$")
# Scoreless fixture line (format A):  12:30  Home FC   v Away FC
FIXTURE_RE = re.compile(
    r"^\s+(?:\d{1,2}:\d{2}\s+)?(.+?)\s+v\s+(.+?)\s*$")
HEADER_MATCHES_RE = re.compile(r"#\s*Matches\s+(\d+)")
COUNTRY_SUFFIX_RE = re.compile(r"\s*\([A-Z]{2,4}\)\s*$")


def _clean_team(name: str) -> str:
    name = COUNTRY_SUFFIX_RE.sub("", name.strip())
    return " ".join(name.split())


def parse_openfootball(text: str, league_name: str,
                       season_start_year: int | None = None) -> tuple[pd.DataFrame, int | None]:
    """Parse football.txt content (both fixture formats).
    season_start_year seeds the year when the first date block omits it.
    Returns (matches_df, header_match_count|None)."""
    rows = []
    header_count = None
    current_date: pd.Timestamp | None = None
    for line in text.splitlines():
        hm = HEADER_MATCHES_RE.search(line)
        if hm:
            header_count = int(hm.group(1))
            continue
        dm = DATE_RE.match(line)
        if dm:
            month = MONTHS[dm.group(1)]
            day = int(dm.group(2))
            if dm.group(3):
                year = int(dm.group(3))
            elif current_date is not None:
                # Year-less date block. Files are NOT strictly chronological
                # (rescheduled matches appear out of order), so pick the
                # candidate year whose date is closest to the previous block
                # (handles both out-of-order blocks and Dec->Jan rollover).
                candidates = {current_date.year, current_date.year + 1}
                if season_start_year is not None:
                    candidates.add(season_start_year)
                    candidates.add(season_start_year + 1)
                best = None
                for y in candidates:
                    try:
                        cand = pd.Timestamp(year=y, month=month, day=day)
                    except ValueError:
                        continue
                    dist = abs((cand - current_date).days)
                    if best is None or dist < best[0]:
                        best = (dist, y)
                if best is None:
                    continue
                year = best[1]
            elif season_start_year is not None:
                year = season_start_year
            else:
                continue  # no year context yet; cannot date this block
            current_date = pd.Timestamp(year=year, month=month, day=day)
            continue
        if current_date is None or line.lstrip().startswith("("):
            continue  # scorer-detail lines in 2025-26 format, or undated block
        mm = MATCH_RE.match(line)
        if mm:
            home, away = mm.group(1), mm.group(2)
            hg, ag, hht, aht = mm.group(3), mm.group(4), mm.group(5), mm.group(6)
        else:
            mb = MATCH_RE_B.match(line)
            if not mb:
                continue
            home, away = mb.group(1), mb.group(6)
            hg, ag, hht, aht = mb.group(2), mb.group(3), mb.group(4), mb.group(5)
        rows.append({
            "date": current_date,
            "league": league_name,
            "home_team": _clean_team(home),
            "away_team": _clean_team(away),
            "home_goals": int(hg),
            "away_goals": int(ag),
            "home_ht_goals": int(hht) if hht else pd.NA,
            "away_ht_goals": int(aht) if aht else pd.NA,
            "is_synthetic": False,
            "data_source": "openfootball",
        })
    df = pd.DataFrame(rows)
    return df, header_count


def parse_fixtures(text: str, league_name: str,
                   season_start_year: int | None = None) -> pd.DataFrame:
    """Parse SCORLESS fixture lines (upcoming matches) from football.txt.

    Only format-A lines (`Home v Away` with no score) are collected;
    played lines (both formats) and scorer-detail lines are skipped.
    Same closest-date year resolution as parse_openfootball.
    """
    rows = []
    current_date: pd.Timestamp | None = None
    for line in text.splitlines():
        dm = DATE_RE.match(line)
        if dm:
            month = MONTHS[dm.group(1)]
            day = int(dm.group(2))
            if dm.group(3):
                year = int(dm.group(3))
            elif current_date is not None:
                candidates = {current_date.year, current_date.year + 1}
                if season_start_year is not None:
                    candidates.add(season_start_year)
                    candidates.add(season_start_year + 1)
                best = None
                for y in candidates:
                    try:
                        cand = pd.Timestamp(year=y, month=month, day=day)
                    except ValueError:
                        continue
                    dist = abs((cand - current_date).days)
                    if best is None or dist < best[0]:
                        best = (dist, y)
                if best is None:
                    continue
                year = best[1]
            elif season_start_year is not None:
                year = season_start_year
            else:
                continue
            current_date = pd.Timestamp(year=year, month=month, day=day)
            continue
        if current_date is None or line.lstrip().startswith("("):
            continue
        if MATCH_RE.match(line) or MATCH_RE_B.match(line):
            continue  # played match with a score — not a fixture
        fm = FIXTURE_RE.match(line)
        if fm and not re.search(r"\d+-\d+", line):
            rows.append({
                "date": current_date, "league": league_name,
                "home_team": _clean_team(fm.group(1)), "away_team": _clean_team(fm.group(2)),
                "data_source": "openfootball",
            })
    return pd.DataFrame(rows, columns=["date", "league", "home_team", "away_team", "data_source"])


def download(repo: str, path: str) -> str | None:
    url = RAW_BASE.format(repo=repo, path=path)
    try:
        resp = requests.get(url, timeout=30)
    except requests.RequestException as exc:
        print(f"  ! download error {url}: {exc}")
        return None
    if resp.status_code != 200:
        return None
    return resp.text


def main() -> int:
    ap = argparse.ArgumentParser(description="Import European results from openfootball (public domain)")
    ap.add_argument("--competitions", nargs="*", default=None,
                    help="registry keys (default: all mapped)")
    ap.add_argument("--seasons", nargs="*", default=None,
                    help="override season labels (default: per-competition list)")
    args = ap.parse_args()

    keys = args.competitions or list(REPO_MAP)
    unknown = [k for k in keys if k not in REPO_MAP]
    if unknown:
        print(f"Unknown/unmapped competitions: {unknown}")
        return 2

    session_total_inserted = 0
    session_fixtures = 0
    for key in keys:
        repo, template, default_seasons = REPO_MAP[key]
        league_name = COMPETITIONS[key]["name"]
        seasons = args.seasons or default_seasons
        frames = []
        fixture_frames = []
        for season in seasons:
            path = template.format(s=season)
            text = download(repo, path)
            if text is None:
                print(f"{league_name} {season}: no file ({repo}/{path}) — skipped")
                continue
            try:
                start_year = int(season[:4])
            except ValueError:
                start_year = None
            df, header = parse_openfootball(text, league_name, season_start_year=start_year)
            note = ""
            if header is not None and len(df) != header:
                note = f" [header says {header} matches; parsed {len(df)} — check qualifiers/playoff lines]"
            print(f"{league_name} {season}: parsed {len(df)} matches{note}")
            frames.append(df)
            fx = parse_fixtures(text, league_name, season_start_year=start_year)
            if len(fx):
                print(f"  fixtures (scoreless): {len(fx)}")
                fixture_frames.append(fx)
        if frames:
            combined = clean_matches(pd.concat(frames, ignore_index=True))
            stats = insert_matches(combined)
            session_total_inserted += stats["inserted"]
            print(f"  -> inserted {stats['inserted']} new, {stats['duplicates']} duplicates")
        if fixture_frames:
            fx_stats = insert_fixtures(pd.concat(fixture_frames, ignore_index=True))
            session_fixtures += fx_stats["inserted"]
            print(f"  -> fixtures inserted {fx_stats['inserted']} new, {fx_stats['duplicates']} duplicates")
    print(f"\nTotal newly inserted: {session_total_inserted} matches, {session_fixtures} fixtures")
    db = load_matches()
    if len(db):
        print("\nMatches per league in database:")
        print(db["league"].value_counts().to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
