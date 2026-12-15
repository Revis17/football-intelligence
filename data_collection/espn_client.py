"""ESPN public scoreboard/standings API client (no key required).

Endpoints used (same ones ESPN's own web frontend calls):
- standings: https://site.api.espn.com/apis/v2/sports/soccer/{slug}/standings?season={year}
- schedule:  https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/teams/{team_id}/schedule?season={year}

All values are parsed defensively (score may be str/int/dict by endpoint).
Nothing here invents data: missing scores stay missing, and matches are
only produced from events the API marks completed.
"""
from __future__ import annotations

import time

import requests

HEADERS = {"User-Agent": "FootballIntelligence/1.0 (personal project; https://github.com/Revis17/football-intelligence)"}
BASE = "https://site.api.espn.com"

# registry key -> ESPN soccer league slug
ESPN_LEAGUES = {
    "premier_league": "eng.1", "championship": "eng.2",
    "la_liga": "esp.1", "la_liga_2": "esp.2",
    "bundesliga": "ger.1", "bundesliga_2": "ger.2",
    "serie_a": "ita.1", "serie_b": "ita.2",
    "ligue_1": "fra.1", "ligue_2": "fra.2",
    "eredivisie": "ned.1", "primeira_liga": "por.1",
    "belgian_pro_league": "bel.1", "scottish_premiership": "sco.1",
    "super_lig": "tur.1", "greek_super_league": "gre.1",
    "austrian_bundesliga": "aus.1", "danish_superliga": "den.1",
    "polish_ekstraklasa": "pol.1", "romanian_liga1": "rou.1",
    "swiss_super_league": "sui.1", "czech_first_league": "cze.1",
    "croatian_hnl": "cro.1", "serbian_superliga": "ser.1",
    "ukrainian_premier_league": "ukr.1", "norwegian_eliteserien": "nor.1",
    "swedish_allsvenskan": "swe.1", "scottish_championship": "sco.2",
    "ucl": "uefa.champions", "uel": "uefa.europa", "uecl": "uefa.conference_league",
}


def _get(url: str, params: dict | None = None, retries: int = 2):
    for attempt in range(retries + 1):
        try:
            resp = requests.get(url, params=params, headers=HEADERS, timeout=60)
        except requests.RequestException:
            return None
        if resp.status_code == 200:
            return resp.json()
        if resp.status_code in (429, 503) and attempt < retries:
            time.sleep(5 * (attempt + 1))
            continue
        return None
    return None


def _score_value(score) -> int | None:
    if score is None:
        return None
    if isinstance(score, dict):
        v = score.get("value")
        return int(v) if v is not None else None
    try:
        return int(float(score))
    except (TypeError, ValueError):
        return None


def fetch_standings(slug: str, season_year: int = 2026) -> dict | None:
    return _get(f"{BASE}/apis/v2/sports/soccer/{slug}/standings", {"season": season_year})


def parse_standings(payload: dict) -> list[dict]:
    """Standings payload -> [{team_id, name, short_name, crest_url, P,W,D,L,GF,GA,GD,Pts}]"""
    children = payload.get("children") or []
    entries = []
    for child in children:
        entries = ((child.get("standings") or {}).get("entries") or [])
        if entries:
            break
    if not entries and payload.get("standings"):
        entries = payload["standings"].get("entries") or []
    rows = []
    for e in entries:
        team = e.get("team") or {}
        stats = {s.get("name"): s.get("value") for s in e.get("stats", [])}
        logos = team.get("logos") or []
        rows.append({
            "team_id": str(team.get("id") or ""),
            "team": team.get("displayName") or team.get("name") or "",
            "name": team.get("displayName") or team.get("name") or "",
            "short_name": team.get("shortDisplayName") or team.get("abbreviation") or "",
            "crest_url": (logos[0].get("href") if logos else None),
            "P": int(stats.get("gamesPlayed", 0) or 0), "W": int(stats.get("wins", 0) or 0),
            "D": int(stats.get("ties", 0) or 0), "L": int(stats.get("losses", 0) or 0),
            "GF": int(stats.get("pointsFor", 0) or 0), "GA": int(stats.get("pointsAgainst", 0) or 0),
            "GD": int(stats.get("pointDifferential", 0) or 0), "Pts": int(stats.get("points", 0) or 0),
        })
    rows = [r for r in rows if r["name"]]
    rows.sort(key=lambda r: (r["pos"] if "pos" in r else 0))
    for i, r in enumerate(rows, start=1):
        r.setdefault("pos", i)
    return rows


def fetch_schedule(slug: str, team_id: str, season_year: int = 2026) -> dict | None:
    return _get(f"{BASE}/apis/site/v2/sports/soccer/{slug}/teams/{team_id}/schedule",
                {"season": season_year})


def parse_schedule(payload: dict, league_name: str) -> tuple[list[dict], list[dict]]:
    """Schedule payload -> (played matches, scoreless fixtures) records."""
    matches, fixtures = [], []
    for event in payload.get("events") or []:
        comps = (event.get("competitions") or [{}])[0]
        # schedule endpoint: status lives on the competition, not the event
        status = (((comps.get("status") or {}).get("type") or {})
                  or ((event.get("status") or {}).get("type") or {}))
        state = status.get("state")
        competitors = comps.get("competitors") or []
        home = next((c for c in competitors if c.get("homeAway") == "home"), None)
        away = next((c for c in competitors if c.get("awayAway") == "away" or c.get("homeAway") == "away"), None)
        if not home or not away:
            continue
        date = str(event.get("date") or "")[:10]
        ht = str((home.get("team") or {}).get("displayName") or "")
        at = str((away.get("team") or {}).get("displayName") or "")
        if not date or not ht or not at:
            continue
        hg, ag = _score_value(home.get("score")), _score_value(away.get("score"))
        completed = (state == "post" or status.get("completed") is True
                     or status.get("name") in ("STATUS_FINAL", "STATUS_FULL_TIME"))
        if completed and hg is not None and ag is not None:
            matches.append({
                "date": date, "league": league_name, "home_team": ht, "away_team": at,
                "home_goals": hg, "away_goals": ag, "is_synthetic": False,
                "data_source": "espn",
            })
        elif state in ("pre", "postponed") or not completed:
            fixtures.append({
                "date": date, "league": league_name, "home_team": ht, "away_team": at,
                "data_source": "espn",
            })
    return matches, fixtures
