"""Shared helpers for dashboard pages."""
from __future__ import annotations

import streamlit as st

from prediction.match_predictor import MatchPredictor


def get_settings() -> dict:
    return st.session_state.get("settings", {"rho": -0.10, "half_life_days": 365.0,
                                              "use_xg": True, "max_goals": 10})


def make_predictor(df, ml_model_name: str | None = None):
    s = get_settings()
    disabled = set(st.session_state.get("disabled_models", []))
    pred = MatchPredictor(df, rho=s["rho"], half_life_days=s["half_life_days"],
                          use_xg=s["use_xg"], max_goals=s["max_goals"], disabled_models=disabled)
    if ml_model_name and ml_model_name != "none" and len(df or []) >= 40:
        try:
            pred.train_ml(ml_model_name)
        except Exception as exc:
            st.caption(f"ML training skipped ({exc})")
    return pred


def league_filter(df):
    leagues = ["All"] + sorted(df["league"].astype(str).unique()) if df is not None and len(df) else ["All"]
    league = st.selectbox("League", leagues, key="league_filter")
    if league != "All" and df is not None and len(df):
        return df[df["league"].astype(str) == league].copy(), league
    return df, league


def team_selectors(df, key_prefix=""):
    teams = sorted(set(df["home_team"].astype(str)) | set(df["away_team"].astype(str))) if df is not None and len(df) else []
    if len(teams) < 2:
        st.warning("Load at least two teams (import CSV or use the synthetic demo dataset).")
        return None, None
    home = st.selectbox("Home team", teams, index=0, key=f"{key_prefix}home")
    away_options = [t for t in teams if t != home]
    away = st.selectbox("Away team", away_options, index=0, key=f"{key_prefix}away")
    return home, away
