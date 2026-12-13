"""Pydantic validation for match records. Missing optional stats stay
missing (None) — they are never filled with invented values.
Provenance fields (`is_synthetic`, `data_source`) make synthetic/demo
data explicitly distinguishable from real recorded data."""
from __future__ import annotations

from datetime import date as date_type

from pydantic import BaseModel, Field, field_validator


class MatchRecord(BaseModel):
    date: date_type
    league: str = "Unknown"
    home_team: str
    away_team: str
    home_goals: int = Field(ge=0)
    away_goals: int = Field(ge=0)
    home_ht_goals: int | None = Field(default=None, ge=0)
    away_ht_goals: int | None = Field(default=None, ge=0)
    home_xg: float | None = Field(default=None, ge=0)
    away_xg: float | None = Field(default=None, ge=0)
    home_xga: float | None = Field(default=None, ge=0)
    away_xga: float | None = Field(default=None, ge=0)
    home_shots: int | None = Field(default=None, ge=0)
    away_shots: int | None = Field(default=None, ge=0)
    home_shots_on_target: int | None = Field(default=None, ge=0)
    away_shots_on_target: int | None = Field(default=None, ge=0)
    home_possession: float | None = Field(default=None, ge=0, le=100)
    away_possession: float | None = Field(default=None, ge=0, le=100)
    home_corners: int | None = Field(default=None, ge=0)
    away_corners: int | None = Field(default=None, ge=0)
    home_yellow: int | None = Field(default=None, ge=0)
    away_yellow: int | None = Field(default=None, ge=0)
    home_red: int | None = Field(default=None, ge=0)
    away_red: int | None = Field(default=None, ge=0)
    is_synthetic: bool = False
    data_source: str = "manual"

    @field_validator("home_team", "away_team")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("team name must not be empty")
        return v

    @field_validator("away_team")
    @classmethod
    def _different(cls, v: str, info) -> str:
        home = info.data.get("home_team")
        if home and v.lower() == home.lower():
            raise ValueError("home and away teams must differ")
        return v
