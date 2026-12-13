"""Registry of European competitions: UEFA cups + top leagues + second tiers.

Two data routes, both real (nothing fabricated):
- Official API (football-data.org v4 codes below): needs FOOTBALL_DATA_API_KEY.
  fetch via data_collection.api_client.fetch_competition().
- CSV download in your own browser from football-data.co.uk country pages
  (their terms: free for personal match-prediction use), then import the
  file in the app (Historical Database page). Their `Div` codes are mapped
  to proper league names here via DIV_TO_LEAGUE.

`div_code` = football-data.co.uk file/Div code (None where the exact code
was not verified — use the country page to confirm before downloading).
`api_code` = football-data.org v4 competition code (None = no API route
registered here; use CSV import).
"""
from __future__ import annotations

# key -> (display name, country/scope, category, div_code, api_code)
COMPETITIONS: dict[str, dict] = {
    # --- UEFA club competitions -------------------------------------------
    "ucl": {"name": "UEFA Champions League", "country": "Europe (UEFA)", "category": "europe_cup", "div_code": "CL", "api_code": "CL"},
    "uel": {"name": "UEFA Europa League", "country": "Europe (UEFA)", "category": "europe_cup", "div_code": "EL", "api_code": "EL"},
    "uecl": {"name": "UEFA Conference League", "country": "Europe (UEFA)", "category": "europe_cup", "div_code": "EC", "api_code": "EC"},
    # --- Top-5 leagues ------------------------------------------------------
    "premier_league": {"name": "Premier League", "country": "England", "category": "top5", "div_code": "E0", "api_code": "PL"},
    "la_liga": {"name": "La Liga", "country": "Spain", "category": "top5", "div_code": "SP1", "api_code": "PD"},
    "bundesliga": {"name": "Bundesliga", "country": "Germany", "category": "top5", "div_code": "D1", "api_code": "BL1"},
    "serie_a": {"name": "Serie A", "country": "Italy", "category": "top5", "div_code": "I1", "api_code": "SA"},
    "ligue_1": {"name": "Ligue 1", "country": "France", "category": "top5", "div_code": "F1", "api_code": "FL1"},
    # --- Other European top flights ----------------------------------------
    "eredivisie": {"name": "Eredivisie", "country": "Netherlands", "category": "europe_league", "div_code": "N1", "api_code": None},
    "primeira_liga": {"name": "Primeira Liga", "country": "Portugal", "category": "europe_league", "div_code": "P1", "api_code": None},
    "belgian_pro_league": {"name": "Belgian Pro League", "country": "Belgium", "category": "europe_league", "div_code": "B1", "api_code": None},
    "scottish_premiership": {"name": "Scottish Premiership", "country": "Scotland", "category": "europe_league", "div_code": "SC0", "api_code": None},
    "super_lig": {"name": "Süper Lig", "country": "Turkey", "category": "europe_league", "div_code": "T1", "api_code": None},
    "greek_super_league": {"name": "Greek Super League", "country": "Greece", "category": "europe_league", "div_code": "G1", "api_code": None},
    "austrian_bundesliga": {"name": "Austrian Bundesliga", "country": "Austria", "category": "europe_league", "div_code": None, "api_code": None},
    "danish_superliga": {"name": "Danish Superliga", "country": "Denmark", "category": "europe_league", "div_code": None, "api_code": None},
    "norwegian_eliteserien": {"name": "Eliteserien", "country": "Norway", "category": "europe_league", "div_code": None, "api_code": None},
    "polish_ekstraklasa": {"name": "Ekstraklasa", "country": "Poland", "category": "europe_league", "div_code": None, "api_code": None},
    "romanian_liga1": {"name": "Liga 1", "country": "Romania", "category": "europe_league", "div_code": None, "api_code": None},
    "swedish_allsvenskan": {"name": "Allsvenskan", "country": "Sweden", "category": "europe_league", "div_code": None, "api_code": None},
    "swiss_super_league": {"name": "Swiss Super League", "country": "Switzerland", "category": "europe_league", "div_code": None, "api_code": None},
    "czech_first_league": {"name": "Czech First League", "country": "Czechia", "category": "europe_league", "div_code": None, "api_code": None},
    "croatian_hnl": {"name": "HNL", "country": "Croatia", "category": "europe_league", "div_code": None, "api_code": None},
    "serbian_superliga": {"name": "Serbian SuperLiga", "country": "Serbia", "category": "europe_league", "div_code": None, "api_code": None},
    "ukrainian_premier_league": {"name": "Ukrainian Premier League", "country": "Ukraine", "category": "europe_league", "div_code": None, "api_code": None},
    # --- Second tiers --------------------------------------------------------
    "championship": {"name": "EFL Championship", "country": "England", "category": "second_tier", "div_code": "E1", "api_code": "BSC"},
    "la_liga_2": {"name": "La Liga 2", "country": "Spain", "category": "second_tier", "div_code": "SP2", "api_code": "SD"},
    "bundesliga_2": {"name": "2. Bundesliga", "country": "Germany", "category": "second_tier", "div_code": "D2", "api_code": "BL2"},
    "serie_b": {"name": "Serie B", "country": "Italy", "category": "second_tier", "div_code": "I2", "api_code": "SB"},
    "ligue_2": {"name": "Ligue 2", "country": "France", "category": "second_tier", "div_code": "F2", "api_code": "FL2"},
    "scottish_championship": {"name": "Scottish Championship", "country": "Scotland", "category": "second_tier", "div_code": "SC1", "api_code": None},
}

DIV_TO_LEAGUE: dict[str, str] = {
    v["div_code"]: v["name"] for v in COMPETITIONS.values() if v.get("div_code")
}

CATEGORY_LABELS = {
    "europe_cup": "UEFA competitions (UCL / UEL / UECL)",
    "top5": "Top-5 European leagues",
    "europe_league": "Other European top flights",
    "second_tier": "Second tiers",
}


def normalize_league(value) -> str:
    """Map a football-data.co.uk Div code (E0, SP1, CL...) or a known
    competition key/name to the proper display name. Unknown values are
    returned unchanged (stripped)."""
    if value is None:
        return "Unknown"
    s = str(value).strip()
    if s in DIV_TO_LEAGUE:
        return DIV_TO_LEAGUE[s]
    key = s.lower().replace(" ", "_").replace("-", "_")
    if key in COMPETITIONS:
        return COMPETITIONS[key]["name"]
    for entry in COMPETITIONS.values():
        if entry["name"].lower() == s.lower():
            return entry["name"]
    return s


def competitions_by_category(category: str) -> list[dict]:
    return [v for v in COMPETITIONS.values() if v["category"] == category]


def api_competitions() -> list[dict]:
    """Competitions with a registered football-data.org v4 API code."""
    return [v for v in COMPETITIONS.values() if v.get("api_code")]


def get_competition(key_or_name: str) -> dict | None:
    key = str(key_or_name).strip().lower().replace(" ", "_").replace("-", "_")
    if key in COMPETITIONS:
        return COMPETITIONS[key]
    s = str(key_or_name).strip().lower()
    for entry in COMPETITIONS.values():
        if entry["name"].lower() == s or (entry.get("api_code") or "").lower() == key:
            return entry
    # lenient: "Europa League" -> "UEFA Europa League", "Champions League" -> UCL
    for entry in COMPETITIONS.values():
        if s and len(s) >= 4 and s in entry["name"].lower():
            return entry
    return None
