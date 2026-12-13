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


def test_div_to_league_covers_top5():
    for code in ["E0", "SP1", "D1", "I1", "F1"]:
        assert code in DIV_TO_LEAGUE
