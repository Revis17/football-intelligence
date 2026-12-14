"""SQLite schema. `matches` has a UNIQUE(date, home, away, league)
constraint so duplicate fixtures can never be stored twice."""
from __future__ import annotations

SCHEMA = """
CREATE TABLE IF NOT EXISTS leagues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS teams (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    short_name TEXT,
    country TEXT,
    league TEXT,
    crest_url TEXT,
    crest_source TEXT,
    primary_color TEXT,
    secondary_color TEXT,
    stadium TEXT,
    website TEXT,
    updated_at TEXT
);
CREATE TABLE IF NOT EXISTS competitions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    country TEXT,
    continent TEXT,
    type TEXT,
    logo_url TEXT,
    logo_source TEXT,
    current_season TEXT,
    api_code TEXT,
    div_code TEXT,
    updated_at TEXT
);
CREATE TABLE IF NOT EXISTS sync_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL DEFAULT (datetime('now')),
    finished_at TEXT,
    source TEXT,
    status TEXT,
    details_json TEXT
);
CREATE TABLE IF NOT EXISTS players (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    team_name TEXT,
    league TEXT,
    position TEXT,
    nationality TEXT,
    age INTEGER,
    photo_url TEXT,
    appearances INTEGER,
    goals INTEGER,
    assists INTEGER,
    minutes_played INTEGER,
    yellow_cards INTEGER,
    red_cards INTEGER,
    injury_status TEXT,
    data_source TEXT,
    updated_at TEXT,
    UNIQUE(name, team_name)
);
CREATE TABLE IF NOT EXISTS matches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    league TEXT NOT NULL DEFAULT 'Unknown',
    home_team TEXT NOT NULL,
    away_team TEXT NOT NULL,
    home_goals INTEGER NOT NULL,
    away_goals INTEGER NOT NULL,
    home_ht_goals INTEGER, away_ht_goals INTEGER,
    home_xg REAL, away_xg REAL, home_xga REAL, away_xga REAL,
    home_shots INTEGER, away_shots INTEGER,
    home_shots_on_target INTEGER, away_shots_on_target INTEGER,
    home_possession REAL, away_possession REAL,
    home_corners INTEGER, away_corners INTEGER,
    home_yellow INTEGER, away_yellow INTEGER,
    home_red INTEGER, away_red INTEGER,
    is_synthetic INTEGER NOT NULL DEFAULT 0,
    data_source TEXT NOT NULL DEFAULT 'manual',
    UNIQUE(date, home_team, away_team, league)
);
CREATE TABLE IF NOT EXISTS fixtures (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    league TEXT NOT NULL DEFAULT 'Unknown',
    home_team TEXT NOT NULL,
    away_team TEXT NOT NULL,
    data_source TEXT NOT NULL DEFAULT 'openfootball',
    UNIQUE(date, home_team, away_team, league)
);
CREATE TABLE IF NOT EXISTS team_stats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    team_id INTEGER REFERENCES teams(id),
    season TEXT,
    played INTEGER, won INTEGER, drawn INTEGER, lost INTEGER,
    goals_for INTEGER, goals_against INTEGER, points INTEGER,
    UNIQUE(team_id, season)
);
CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    home_team TEXT, away_team TEXT, league TEXT, fixture_date TEXT,
    lambda_home REAL, lambda_away REAL,
    p_home REAL, p_draw REAL, p_away REAL,
    model_versions TEXT, reliability TEXT
);
CREATE TABLE IF NOT EXISTS model_evaluations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    model_name TEXT NOT NULL, metric TEXT NOT NULL, value REAL,
    n_samples INTEGER, notes TEXT
);
CREATE TABLE IF NOT EXISTS api_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE, base_url TEXT, notes TEXT
);
CREATE TABLE IF NOT EXISTS model_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL, version TEXT NOT NULL,
    params_json TEXT, created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(name, version)
);
"""
