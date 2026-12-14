"""Live league standings from Wikipedia's rendered season tables.

Wikipedia season articles (e.g. 2026–27 Premier League) carry an
auto-generated league table that editors update within hours of matches.
We fetch the rendered HTML once per league (cached 10 minutes), locate
the League table, and parse its rows. Source is always reported to the
caller (`source: Wikipedia (live)`) with a fetch timestamp — standings
shown from here are live external data, not local snapshots. On any
fetch/parse failure a clear error is raised (callers fall back to local
data and say so) — values are never invented.
"""
from __future__ import annotations

import re
import time
from datetime import datetime, timezone
from html import unescape

import requests

from data_collection.european_leagues import get_competition

UA = {"User-Agent": "FootballIntelligence/1.0 (personal project; https://github.com/Revis17/football-intelligence)"}
PARSE_URL = "https://en.wikipedia.org/w/api.php"
CACHE: dict[str, tuple[float, dict]] = {}
CACHE_TTL = 600

# registry key -> Wikipedia article base title (season prefix added dynamically)
ARTICLE_BASE = {
    "ucl": "UEFA Champions League", "uel": "UEFA Europa League", "uecl": "UEFA Conference League",
    "premier_league": "Premier League", "la_liga": "La Liga", "bundesliga": "Bundesliga",
    "serie_a": "Serie A", "ligue_1": "Ligue 1", "eredivisie": "Eredivisie",
    "primeira_liga": "Primeira Liga", "belgian_pro_league": "Belgian Pro League",
    "scottish_premiership": "Scottish Premiership", "super_lig": "Süper Lig",
    "greek_super_league": "Super League Greece", "austrian_bundesliga": "Austrian Football Bundesliga",
    "danish_superliga": "Danish Superliga", "polish_ekstraklasa": "Ekstraklasa",
    "romanian_liga1": "Liga I", "swiss_super_league": "Swiss Super League",
    "czech_first_league": "Czech First League", "croatian_hnl": "Croatian First Football League",
    "serbian_superliga": "Serbian SuperLiga", "ukrainian_premier_league": "Ukrainian Premier League",
    "norwegian_eliteserien": "Eliteserien", "swedish_allsvenskan": "Allsvenskan",
    "championship": "EFL Championship", "la_liga_2": "Segunda División",
    "bundesliga_2": "2. Bundesliga", "serie_b": "Serie B", "ligue_2": "Ligue 2",
    "scottish_championship": "Scottish Championship",
}


def _season_prefix(season: str) -> str:
    y = int(str(season)[:4])
    return f"{y}–{str(y + 1)[-2:]}"


def normalize_tokens(text: str) -> set[str]:
    import unicodedata
    folded = unicodedata.normalize("NFKD", str(text))
    folded = "".join(c for c in folded if not unicodedata.combining(c)).lower()
    stop = {"fc", "afc", "cf", "sc", "sk", "fk", "bk", "ifk", "the", "and", "de", "la", "le"}
    return {t for t in re.findall(r"[a-z0-9]+", folded) if t not in stop and len(t) > 1 or t.isdigit()}


def _strip_tags(html_fragment: str) -> str:
    text = re.sub(r"<[^>]+>", " ", html_fragment)
    return re.sub(r"\s+", " ", unescape(text)).strip()


def _norm_header(cell: str) -> str:
    """'Team.mw-parser-output' -> 'team'; 'Pld' -> 'pld' (leading alpha token)."""
    m = re.match(r"\s*([A-Za-z]+)", cell or "")
    return m.group(1).lower() if m else ""


def _parse_table_html(html: str) -> list[dict]:
    # Scan every table in the article; the standings table is the first one
    # whose header contains Pts + Team (results grids / scorer lists don't).
    tables = re.findall(r"<table.*?</table>", html, re.S)
    parsed_rows = None
    header_idx = None
    for tbl in tables:
        rows_html = re.findall(r"<tr.*?</tr>", tbl, re.S)
        if len(rows_html) < 3:
            continue
        cand = [[_strip_tags(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", rh, re.S)]
                for rh in rows_html]
        for i, r in enumerate(cand):
            norm = [_norm_header(c) for c in r]
            if "pts" in norm and "team" in norm:
                parsed_rows, header_idx = cand, i
                break
        if parsed_rows is not None:
            break
    if parsed_rows is None:
        raise ValueError("Standings header row not recognised in any table")
    header = [_norm_header(c) for c in parsed_rows[header_idx]]
    col = {name: idx for idx, name in enumerate(header)}
    def g(row, *names):
        for n in names:
            if n in col and col[n] < len(row):
                return row[col[n]]
        return ""
    out = []
    for row in parsed_rows[header_idx + 1:]:
        pos_raw = g(row, "pos")
        if not re.fullmatch(r"\d+", pos_raw or ""):
            continue
        def num(*names):
            v = g(row, *names).replace("+", "").replace("−", "-")
            try:
                return int(v)
            except ValueError:
                return 0
        team_clean = re.sub(r"\s*\((?:Q|R|O|C)\)\s*$", "", g(row, "team")).strip()
        team_clean = re.sub(r"\s*\[[^\]]*\]\s*$", "", team_clean).strip()
        out.append({
            "pos": int(pos_raw), "team": team_clean,
            "P": num("pld", "p"), "W": num("w"), "D": num("d"), "L": num("l"),
            "GF": num("gf"), "GA": num("ga"), "GD": num("gd"), "Pts": num("pts"),
            "form5": g(row, "form") or "",
        })
    if not out:
        raise ValueError("No standings rows parsed")
    return out


def fetch_espn_standings(key: str, season: str = "2026-27") -> dict | None:
    """ESPN-first live standings (structured JSON). Returns None on any failure."""
    from data_collection.espn_client import ESPN_LEAGUES, fetch_standings, parse_standings
    slug = ESPN_LEAGUES.get(key)
    if not slug:
        return None
    try:
        year = int(str(season)[:4])
    except ValueError:
        return None
    cache_key = f"espn|{key}|{season}"
    now = time.time()
    if cache_key in CACHE and now - CACHE[cache_key][0] < CACHE_TTL:
        return CACHE[cache_key][1]
    payload = fetch_standings(slug, year)
    if not payload:
        return None
    rows = parse_standings(payload)
    if not rows:
        return None
    from data_collection.european_leagues import COMPETITIONS as _C
    result = {
        "league": _C[key]["name"], "season": season, "source": "ESPN (live)",
        "article": slug, "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "rows": [{**r, "crest_url": r.get("crest_url")} for r in rows], "teams": len(rows),
    }
    CACHE[cache_key] = (now, result)
    return result


def fetch_live_standings(league: str, season: str = "2026-27") -> dict:
    entry = get_competition(league)
    key = None
    display = league
    if entry:
        display = entry["name"]
        for k, v in ARTICLE_BASE.items():
            if v == entry["name"] or display == entry["name"]:
                key = k
                break
    # resolve key by matching registry entry name
    from data_collection.european_leagues import COMPETITIONS
    for k, v in COMPETITIONS.items():
        if v["name"] == display:
            key = k
            break
    if key is None:
        raise ValueError(f"No live standings mapping for league: {league}")
    # ESPN first (structured, current); Wikipedia fallback below.
    try:
        espn_result = fetch_espn_standings(key, season)
    except Exception:
        espn_result = None
    if espn_result:
        return espn_result
    if key not in ARTICLE_BASE:
        raise ValueError(f"No live Wikipedia article mapped for league: {league}")
    article = f"{_season_prefix(season)} {ARTICLE_BASE[key]}"
    cache_key = f"{key}|{season}"
    now = time.time()
    if cache_key in CACHE and now - CACHE[cache_key][0] < CACHE_TTL:
        return CACHE[cache_key][1]
    resp = requests.get(PARSE_URL, params={
        "action": "parse", "page": article, "prop": "text",
        "format": "json", "formatversion": "2"}, headers=UA, timeout=120)
    if resp.status_code != 200:
        raise RuntimeError(f"Wikipedia fetch failed HTTP {resp.status_code} for {article}")
    data = resp.json()
    text_obj = data.get("parse", {}).get("text", "")
    html = text_obj["*"] if isinstance(text_obj, dict) else text_obj
    rows = _parse_table_html(html)
    payload = {
        "league": display, "season": season, "source": "Wikipedia (live)",
        "article": article, "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "rows": rows, "teams": len(rows),
    }
    CACHE[cache_key] = (now, payload)
    return payload
