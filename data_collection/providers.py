"""Provider architecture: one interface, provider-specific clients,
unified records, health reporting, graceful fallback.

Providers never fabricate data:
- FootballDataOrgProvider: needs FOOTBALL_DATA_API_KEY; supplies matches,
  teams (with crests when the API provides them). Without a key it reports
  `available=False` and returns empty results.
- OpenFootballProvider: public-domain files via scripts/import_openfootball
  (parser + REPO_MAP); supplies historical matches for mapped competitions;
  team crests are NOT supplied by this source (unknown, not invented).
- LocalDatabaseProvider: derives teams/competitions from already-imported
  matches (the always-available fallback).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class ProviderHealth:
    name: str
    available: bool
    detail: str
    capabilities: list[str] = field(default_factory=list)


class FootballDataOrgProvider:
    name = "football-data.org"

    def health(self) -> ProviderHealth:
        has_key = bool(os.environ.get("FOOTBALL_DATA_API_KEY"))
        return ProviderHealth(
            name=self.name, available=has_key,
            detail=("API key configured" if has_key else "FOOTBALL_DATA_API_KEY not set in .env"),
            capabilities=["matches", "teams", "crests"] if has_key else [])

    def fetch_matches(self, competition_key: str, season: int | None = None):
        from data_collection.api_client import fetch_competition
        return fetch_competition(competition_key, season=season)

    def fetch_teams(self, competition_key: str, season: int | None = None) -> list[dict]:
        from data_collection.api_client import fetch_teams as _fetch_teams
        from data_collection.european_leagues import get_competition
        entry = get_competition(competition_key)
        if entry is None or not entry.get("api_code"):
            return []
        return _fetch_teams(entry["api_code"], season=season)


class LocalDatabaseProvider:
    name = "local database (CSV / manual imports)"

    def health(self) -> ProviderHealth:
        return ProviderHealth(name=self.name, available=True,
                              detail="Always available: CSV import + manual entry",
                              capabilities=["matches", "teams"])

    def derived_teams(self, df) -> list[dict]:
        """Team records derived from imported matches (no crests: unknown)."""
        from data_collection.european_leagues import COMPETITIONS, normalize_league
        by_name = {e["name"]: e for e in COMPETITIONS.values()}
        records: dict[str, dict] = {}
        if df is None or len(df) == 0:
            return []
        for league_name in sorted(df["league"].astype(str).unique()):
            entry = by_name.get(normalize_league(league_name))
            sub = df[df["league"].astype(str) == league_name]
            for team in sorted(set(sub["home_team"].astype(str)) | set(sub["away_team"].astype(str))):
                records.setdefault(team, {
                    "name": team, "short_name": None,
                    "country": entry["country"] if entry else None,
                    "league": normalize_league(league_name),
                    "crest_url": None, "crest_source": None,
                    "primary_color": None, "secondary_color": None,
                    "stadium": None, "website": None,
                })
        return list(records.values())


def all_providers_health() -> list[dict]:
    providers = [FootballDataOrgProvider(), LocalDatabaseProvider()]
    out = []
    for p in providers:
        h = p.health()
        out.append({"name": h.name, "available": h.available, "detail": h.detail,
                    "capabilities": h.capabilities})
    return out


def derive_short_name(name: str) -> str:
    """Generated abbreviation (not an official short name) used only as a
    display fallback until a provider supplies shortName."""
    words = [w for w in str(name).replace("&", "and").split()
             if w.lower() not in {"fc", "afc", "cf", "sc", "sk", "fk", "the"}]
    if not words:
        return str(name).strip()[:12]
    if len(words) == 1:
        return words[0][:12]
    return " ".join(words[:2])[:18]
