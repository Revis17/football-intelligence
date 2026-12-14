import pandas as pd
import pytest

from database.db import backup_db, init_db, insert_matches, load_matches


def _df():
    return pd.DataFrame([{
        "date": "2024-08-01", "league": "Test", "home_team": "Alpha", "away_team": "Beta",
        "home_goals": 2, "away_goals": 1, "is_synthetic": True, "data_source": "test",
    }])


def test_insert_and_load(tmp_path):
    db = tmp_path / "t.db"
    init_db(db)
    stats = insert_matches(_df(), db_path=db)
    assert stats == {"inserted": 1, "duplicates": 0}
    loaded = load_matches(db_path=db)
    assert len(loaded) == 1
    assert loaded.iloc[0]["home_team"] == "Alpha"
    assert bool(loaded.iloc[0]["is_synthetic"]) is True


def test_duplicate_rejected(tmp_path):
    db = tmp_path / "t.db"
    insert_matches(_df(), db_path=db)
    stats = insert_matches(_df(), db_path=db)
    assert stats["inserted"] == 0 and stats["duplicates"] == 1
    assert len(load_matches(db_path=db)) == 1


def test_insert_fixtures_dedup(tmp_path):
    from database.db import insert_fixtures, load_fixtures
    db = tmp_path / "fx.db"
    df = pd.DataFrame([{"date": "2026-09-01", "league": "Premier League",
                        "home_team": "Arsenal FC", "away_team": "Chelsea FC",
                        "data_source": "openfootball"}])
    assert insert_fixtures(df, db_path=db) == {"inserted": 1, "duplicates": 0}
    assert insert_fixtures(df, db_path=db) == {"inserted": 0, "duplicates": 1}
    loaded = load_fixtures(db_path=db, league="Premier League")
    assert len(loaded) == 1


def test_backup_created(tmp_path):
    db = tmp_path / "t.db"
    insert_matches(_df(), db_path=db)
    path = backup_db(db_path=db, backup_dir=tmp_path / "backups")
    assert path.exists()


def test_csv_importer_aliases_and_missing_optional(tmp_path):
    from data_collection.csv_importer import import_csv
    p = tmp_path / "m.csv"
    p.write_text("Date,HT,AT,FTHG,FTAG,H\n2024-08-01,Alpha,Beta,2,1,x\n", encoding="utf-8")
    df = import_csv(str(p))
    assert df.iloc[0]["home_goals"] == 2
    assert pd.isna(df.iloc[0]["home_xg"])  # missing stays missing


def test_validation_rejects_same_team():
    from data_collection.data_validation import MatchRecord
    with pytest.raises(Exception):
        MatchRecord(date="2024-08-01", home_team="A", away_team="A", home_goals=1, away_goals=0)
