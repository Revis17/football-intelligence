"""SQLite access layer: safe schema init, dedup inserts, queries, backup."""
from __future__ import annotations

import logging
import shutil
import sqlite3
import sys
from pathlib import Path

import pandas as pd

from database.schema import SCHEMA

log = logging.getLogger(__name__)
if getattr(sys, "frozen", False):
    # PyInstaller desktop build: keep the DB writable next to the .exe,
    # never inside the read-only-ish bundle directory.
    DEFAULT_DB = Path(sys.executable).resolve().parent / "data" / "database" / "football.db"
else:
    DEFAULT_DB = Path(__file__).resolve().parents[1] / "data" / "database" / "football.db"

MATCH_COLUMNS = ["date", "league", "home_team", "away_team", "home_goals", "away_goals",
                 "home_ht_goals", "away_ht_goals", "home_xg", "away_xg", "home_xga", "away_xga",
                 "home_shots", "away_shots", "home_shots_on_target", "away_shots_on_target",
                 "home_possession", "away_possession", "home_corners", "away_corners",
                 "home_yellow", "away_yellow", "home_red", "away_red", "is_synthetic", "data_source"]


def connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    path = Path(db_path) if db_path else DEFAULT_DB
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    return conn


# Columns added after first release; ensured on existing DBs via ALTER TABLE.
TEAM_EXTRA_COLUMNS = {
    "short_name": "TEXT", "country": "TEXT", "league": "TEXT",
    "crest_url": "TEXT", "crest_source": "TEXT",
    "primary_color": "TEXT", "secondary_color": "TEXT",
    "stadium": "TEXT", "website": "TEXT", "updated_at": "TEXT",
}


def ensure_columns(conn: sqlite3.Connection) -> None:
    existing = {row[1] for row in conn.execute("PRAGMA table_info(teams)").fetchall()}
    for col, decl in TEAM_EXTRA_COLUMNS.items():
        if col not in existing:
            conn.execute(f"ALTER TABLE teams ADD COLUMN {col} {decl}")


def init_db(db_path: str | Path | None = None) -> Path:
    path = Path(db_path) if db_path else DEFAULT_DB
    with connect(path) as conn:
        conn.executescript(SCHEMA)
        ensure_columns(conn)
        conn.commit()
    log.info("Database initialised at %s", path)
    return path


def backup_db(db_path: str | Path | None = None, backup_dir: str | Path | None = None) -> Path:
    src = Path(db_path) if db_path else DEFAULT_DB
    dst_dir = Path(backup_dir) if backup_dir else src.parent / "backups"
    dst_dir.mkdir(parents=True, exist_ok=True)
    ts = pd.Timestamp.now().strftime("%Y%m%d_%H%M%S")
    dst = dst_dir / f"football_{ts}.db"
    shutil.copy2(src, dst)
    return dst


def _clean(v):
    if v is None:
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    return v


def insert_matches(df: pd.DataFrame, db_path: str | Path | None = None) -> dict:
    """Insert with INSERT OR IGNORE on the unique fixture key.
    Returns {inserted, duplicates}."""
    if df is None or len(df) == 0:
        return {"inserted": 0, "duplicates": 0}
    init_db(db_path)
    inserted = duplicates = 0
    cols = [c for c in MATCH_COLUMNS if c in df.columns]
    placeholders = ", ".join("?" * len(cols))
    sql = f"INSERT OR IGNORE INTO matches ({', '.join(cols)}) VALUES ({placeholders})"
    with connect(db_path) as conn:
        for _, r in df.iterrows():
            vals = []
            for c in cols:
                v = _clean(r.get(c))
                if c == "date" and v is not None:
                    v = pd.to_datetime(v).strftime("%Y-%m-%d")
                if c == "is_synthetic" and v is not None:
                    v = 1 if str(v).lower() in ("true", "1", "yes") or v is True else 0
                vals.append(v)
            cur = conn.execute(sql, vals)
            if cur.rowcount and cur.rowcount > 0:
                inserted += 1
            else:
                duplicates += 1
        conn.commit()
    return {"inserted": inserted, "duplicates": duplicates}


def load_matches(db_path: str | Path | None = None, league: str | None = None) -> pd.DataFrame:
    init_db(db_path)
    q = "SELECT * FROM matches"
    params: tuple = ()
    if league and league != "All":
        q += " WHERE league = ?"; params = (league,)
    q += " ORDER BY date"
    with connect(db_path) as conn:
        df = pd.read_sql_query(q, conn, params=params)
    if len(df):
        df["date"] = pd.to_datetime(df["date"])
        df["is_synthetic"] = df["is_synthetic"].astype(bool) if "is_synthetic" in df else False
    return df


def save_prediction(record: dict, db_path: str | Path | None = None) -> int:
    init_db(db_path)
    cols = ["home_team", "away_team", "league", "fixture_date", "lambda_home", "lambda_away",
            "p_home", "p_draw", "p_away", "model_versions", "reliability"]
    q = f"INSERT INTO predictions ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})"
    with connect(db_path) as conn:
        cur = conn.execute(q, [record.get(c) for c in cols])
        conn.commit()
        return int(cur.lastrowid)


def save_evaluation(model_name: str, metric: str, value: float, n_samples: int | None = None,
                    notes: str = "", db_path: str | Path | None = None) -> None:
    init_db(db_path)
    with connect(db_path) as conn:
        conn.execute("INSERT INTO model_evaluations (model_name, metric, value, n_samples, notes) VALUES (?,?,?,?,?)",
                     (model_name, metric, float(value), n_samples, notes))
        conn.commit()


def insert_fixtures(df: pd.DataFrame, db_path: str | Path | None = None) -> dict:
    """Insert scoreless fixtures (upcoming matches) with dedup on the
    unique fixture key. Columns: date, league, home_team, away_team[, data_source]."""
    if df is None or len(df) == 0:
        return {"inserted": 0, "duplicates": 0}
    init_db(db_path)
    inserted = duplicates = 0
    with connect(db_path) as conn:
        for _, r in df.iterrows():
            date_str = pd.Timestamp(r["date"]).strftime("%Y-%m-%d")
            cur = conn.execute(
                "INSERT OR IGNORE INTO fixtures (date, league, home_team, away_team, data_source) VALUES (?,?,?,?,?)",
                (date_str, str(r.get("league", "Unknown")), str(r["home_team"]),
                 str(r["away_team"]), str(r.get("data_source", "openfootball"))))
            if cur.rowcount:
                inserted += 1
            else:
                duplicates += 1
        conn.commit()
    return {"inserted": inserted, "duplicates": duplicates}


def load_fixtures(db_path: str | Path | None = None, league: str | None = None) -> pd.DataFrame:
    init_db(db_path)
    q, params = "SELECT * FROM fixtures", ()
    if league and league != "All":
        q += " WHERE league=?"; params = (league,)
    q += " ORDER BY date, home_team"
    with connect(db_path) as conn:
        df = pd.read_sql_query(q, conn, params=params)
    if len(df):
        df["date"] = pd.to_datetime(df["date"])
    return df


def load_evaluations(db_path: str | Path | None = None) -> pd.DataFrame:
    init_db(db_path)
    with connect(db_path) as conn:
        return pd.read_sql_query("SELECT * FROM model_evaluations ORDER BY id", conn)


# --------------------------------------------------------------------------
# Teams / competitions registry (logos come from providers only; the UI
# falls back to a monogram avatar when crest_url is empty — never a fake crest)
# --------------------------------------------------------------------------
TEAM_COLUMNS = ["name", "short_name", "country", "league", "crest_url", "crest_source",
                "primary_color", "secondary_color", "stadium", "website"]


def upsert_teams(records: list[dict], db_path: str | Path | None = None) -> dict:
    """Insert/update teams by unique name. Existing non-empty fields are
    only overwritten by non-empty new values (provider data wins, local
    derivations never erase a real crest/website)."""
    init_db(db_path)
    inserted = updated = 0
    with connect(db_path) as conn:
        for rec in records:
            name = str(rec.get("name", "")).strip()
            if not name:
                continue
            existing = conn.execute("SELECT * FROM teams WHERE name=?", (name,)).fetchone()
            values = {c: _clean(rec.get(c)) for c in TEAM_COLUMNS[1:]}
            if existing is None:
                cols = ["name"] + TEAM_COLUMNS[1:] + ["updated_at"]
                vals = [name] + [values[c] for c in TEAM_COLUMNS[1:]] + [pd.Timestamp.now().isoformat(timespec="seconds")]
                conn.execute(f"INSERT INTO teams ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", vals)
                inserted += 1
            else:
                sets, vals = [], []
                for c in TEAM_COLUMNS[1:]:
                    if values[c] is not None and values[c] != "":
                        sets.append(f"{c}=?"); vals.append(values[c])
                if sets:
                    sets.append("updated_at=?"); vals.append(pd.Timestamp.now().isoformat(timespec="seconds"))
                    vals.append(name)
                    conn.execute(f"UPDATE teams SET {', '.join(sets)} WHERE name=?", vals)
                    updated += 1
        conn.commit()
    return {"inserted": inserted, "updated": updated}


def load_teams(db_path: str | Path | None = None) -> pd.DataFrame:
    init_db(db_path)
    with connect(db_path) as conn:
        return pd.read_sql_query("SELECT * FROM teams ORDER BY league, name", conn)


def team_crest_map(db_path: str | Path | None = None) -> dict[str, str]:
    df = load_teams(db_path)
    if not len(df) or "crest_url" not in df.columns:
        return {}
    return {str(r["name"]): str(r["crest_url"]) for _, r in df.iterrows()
            if r.get("crest_url") and str(r["crest_url"]).strip()}


COMPETITION_COLUMNS = ["key", "name", "country", "continent", "type", "logo_url",
                       "logo_source", "current_season", "api_code", "div_code"]


def upsert_competitions(records: list[dict], db_path: str | Path | None = None) -> dict:
    init_db(db_path)
    inserted = updated = 0
    with connect(db_path) as conn:
        for rec in records:
            key = str(rec.get("key", "")).strip()
            if not key:
                continue
            existing = conn.execute("SELECT id FROM competitions WHERE key=?", (key,)).fetchone()
            vals = [_clean(rec.get(c)) for c in COMPETITION_COLUMNS]
            if existing is None:
                cols = COMPETITION_COLUMNS + ["updated_at"]
                conn.execute(f"INSERT INTO competitions ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                             vals + [pd.Timestamp.now().isoformat(timespec="seconds")])
                inserted += 1
            else:
                sets = [f"{c}=?" for c in COMPETITION_COLUMNS[1:] if rec.get(c) not in (None, "")]
                params = [rec[c] for c in COMPETITION_COLUMNS[1:] if rec.get(c) not in (None, "")]
                if sets:
                    sets.append("updated_at=?"); params.append(pd.Timestamp.now().isoformat(timespec="seconds"))
                    params.append(key)
                    conn.execute(f"UPDATE competitions SET {', '.join(sets)} WHERE key=?", params)
                    updated += 1
        conn.commit()
    return {"inserted": inserted, "updated": updated}


def load_competitions(db_path: str | Path | None = None) -> pd.DataFrame:
    init_db(db_path)
    with connect(db_path) as conn:
        return pd.read_sql_query("SELECT * FROM competitions ORDER BY country, name", conn)


def save_sync_run(source: str, status: str, details: dict,
                  db_path: str | Path | None = None) -> int:
    import json as _json
    init_db(db_path)
    with connect(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO sync_runs (finished_at, source, status, details_json) VALUES (datetime('now'),?,?,?)",
            (source, status, _json.dumps(details, default=str)))
        conn.commit()
        return int(cur.lastrowid)


def load_last_sync(db_path: str | Path | None = None) -> dict | None:
    import json as _json
    init_db(db_path)
    with connect(db_path) as conn:
        row = conn.execute("SELECT * FROM sync_runs ORDER BY id DESC LIMIT 1").fetchone()
    if row is None:
        return None
    out = dict(row)
    try:
        out["details"] = _json.loads(out.pop("details_json") or "{}")
    except Exception:
        out["details"] = {}
    return out
