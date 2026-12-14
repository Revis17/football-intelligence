import pandas as pd
import pytest

from data_collection.european_leagues import (
    COMPETITIONS, DIV_TO_LEAGUE, get_competition, normalize_league,
)
from data_collection.csv_importer import import_csv
from data_collection.preprocessing import clean_matches


def test_registry_has_ucl_uel_uecl_and_top5():
    for key in ["ucl", "uel", "uecl"]:
        assert key in COMPETITIONS
        assert COMPETITIONS[key]["category"] == "europe_cup"
    top5 = {v["name"] for v in COMPETITIONS.values() if v["category"] == "top5"}
    assert {"Premier League", "La Liga", "Bundesliga", "Serie A", "Ligue 1"} <= top5


def test_every_competition_has_a_route():
    # route = verified Div/API code, or the source's country page CSV
    # (div_code=None entries: check the country page for the exact file code)
    for e in COMPETITIONS.values():
        assert e["name"] and e["country"] and e["category"], e
        assert e["div_code"] or e["api_code"] or e["category"] == "europe_league", e


def test_normalize_div_codes_and_names():
    assert normalize_league("E0") == "Premier League"
    assert normalize_league("SP1") == "La Liga"
    assert normalize_league("CL") == "UEFA Champions League"
    assert normalize_league("premier league") == "Premier League"
    assert normalize_league("SomeOtherLeague") == "SomeOtherLeague"


def test_get_competition_by_code_and_name():
    assert get_competition("CL")["name"] == "UEFA Champions League"
    assert get_competition("Europa League") is not None
    assert get_competition("uecl")["api_code"] == "EC"
    assert get_competition("no-such-thing") is None


def test_fetch_competition_without_api_code_raises():
    from data_collection.api_client import fetch_competition
    with pytest.raises(ValueError):
        fetch_competition("eredivisie")  # registered, CSV-only route


def test_uk_format_csv_import_dayfirst_and_div_mapping(tmp_path):
    """football-data.co.uk style file: Div, DD/MM/YYYY, Home/Away/FTHG/FTAG."""
    p = tmp_path / "E0.csv"
    p.write_text(
        "Div,Date,Home,Away,FTHG,FTAG,HTHG,HTAG,HS,AS\n"
        "E0,16/08/2025,Arsenal,Chelsea,2,1,1,0,14,9\n"
        "E0,25/12/2025,Chelsea,Liverpool,0,0,0,0,8,11\n",
        encoding="utf-8",
    )
    df = clean_matches(import_csv(str(p)))
    assert len(df) == 2
    assert set(df["league"]) == {"Premier League"}  # Div E0 mapped to proper name
    # dayfirst: 16/08 is 16 Aug (not invalid month-first), 25/12 is 25 Dec
    assert pd.Timestamp(df.iloc[0]["date"]) == pd.Timestamp("2025-08-16")
    assert pd.Timestamp(df.iloc[1]["date"]) == pd.Timestamp("2025-12-25")
    assert df.iloc[0]["home_ht_goals"] == 1
    assert df.iloc[0]["home_shots"] == 14


def _load_importer():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location(
        "import_openfootball", Path(__file__).resolve().parents[1] / "scripts" / "import_openfootball.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_iso_date_csv_import_not_swapped_or_crashing(tmp_path):
    """Regression: ISO dates must parse exactly (dayfirst must not apply)."""
    p = tmp_path / "iso.csv"
    p.write_text(
        "date,league,home_team,away_team,home_goals,away_goals\n"
        "2024-08-10,Test,A,B,1,0\n"
        "2024-09-07,Test,C,D,2,2\n"
        "2024-12-25,Test,E,F,0,1\n",
        encoding="utf-8",
    )
    df = import_csv(str(p))
    assert [str(d.date()) for d in df["date"]] == ["2024-08-10", "2024-09-07", "2024-12-25"]


def test_openfootball_format_a_home_v_away():
    m = _load_importer()
    text = """= Test League 2024/25
# Matches    2

  Sat Aug 17 2024
    12:30  Arsenal FC      v Chelsea FC     2-0 (1-0)
           Leeds United    v Everton FC     1-1 (0-1)
"""
    df, header = m.parse_openfootball(text, "Test League", season_start_year=2024)
    assert header == 2 and len(df) == 2
    assert df.iloc[0]["home_team"] == "Arsenal FC"
    assert df.iloc[0]["home_ht_goals"] == 1


def test_openfootball_format_b_score_before_away_and_year_rollover():
    m = _load_importer()
    text = """= Test League 2023/24
# Matches    3

Sat Aug 11
  20:00  Burnley FC               0-3 (0-2)  Manchester City FC
Sat Dec 30
  15:00  Arsenal FC               2-1 (2-0)  Chelsea FC
Sat Jan 6
  15:00  Chelsea FC               1-1 (0-0)  Arsenal FC
"""
    df, header = m.parse_openfootball(text, "Test League", season_start_year=2023)
    assert header == 3 and len(df) == 3
    # first block has no year -> seeded from season_start_year
    assert str(df.iloc[0]["date"].date()) == "2023-08-11"
    # Dec -> Jan rollover increments the year
    assert str(df.iloc[2]["date"].date()) == "2024-01-06"
    assert df.iloc[0]["away_team"] == "Manchester City FC"
    assert df.iloc[0]["away_ht_goals"] == 2


def test_openfootball_out_of_order_date_blocks_keep_year():
    """Rescheduled matches appear out of chronological order in the files;
    a May block after a July block must stay in the same year."""
    m = _load_importer()
    text = """= Test League 2023/24
# Matches    3

Sat Jul 29 2023
  15:00  A FC  1-0 (0-0)  B FC
Wed May 3
  19:00  C FC  2-2 (1-1)  D FC
Sat Dec 30
  15:00  E FC  0-1 (0-1)  F FC
"""
    df, header = m.parse_openfootball(text, "Test League", season_start_year=2023)
    assert len(df) == 3
    assert [str(d.date()) for d in df["date"]] == ["2023-07-29", "2023-05-03", "2023-12-30"]


def test_clean_matches_nulls_impossible_half_time_scores():
    df = pd.DataFrame([{
        "date": "2023-12-19", "league": "Süper Lig", "home_team": "A", "away_team": "B",
        "home_goals": 0, "away_goals": 3, "home_ht_goals": 1, "away_ht_goals": 1,
    }, {
        "date": "2024-08-16", "league": "Premier League", "home_team": "C", "away_team": "D",
        "home_goals": 2, "away_goals": 1, "home_ht_goals": 1, "away_ht_goals": 0,
    }])
    out = clean_matches(df)
    assert pd.isna(out.loc[out["home_team"] == "A", "home_ht_goals"].iloc[0])
    assert out.loc[out["home_team"] == "A", "home_goals"].iloc[0] == 0  # FT untouched
    assert out.loc[out["home_team"] == "C", "home_ht_goals"].iloc[0] == 1  # valid HT kept


def test_parse_fixtures_scoreless_only():
    m = _load_importer()
    text = """= Test League 2026/27
# Matches    2

Sat Aug 15 2026
    15:00  A FC  v B FC
           C FC  v D FC  2-1 (1-0)
"""
    fx = m.parse_fixtures(text, "Test League", season_start_year=2026)
    assert len(fx) == 1  # only the scoreless fixture
    assert fx.iloc[0]["home_team"] == "A FC"
    assert str(fx.iloc[0]["date"].date()) == "2026-08-15"


def test_clean_matches_canonicalizes_team_aliases():
    df = pd.DataFrame([{
        "date": "2026-08-15", "league": "Premier League", "home_team": "Arsenal",
        "away_team": "Liverpool", "home_goals": 1, "away_goals": 1,
    }])
    out = clean_matches(df)
    assert out.iloc[0]["home_team"] == "Arsenal FC"
    assert out.iloc[0]["away_team"] == "Liverpool FC"


def test_div_to_league_covers_top5():
    for code in ["E0", "SP1", "D1", "I1", "F1"]:
        assert code in DIV_TO_LEAGUE
