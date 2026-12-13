import streamlit as st
from analysis.league_analysis import league_summary, league_table
from dashboard.pages.common import league_filter


def render(df):
    st.header("🏆 League Analysis")
    if df is None or len(df) == 0:
        st.info("Load data first."); return
    df, league = league_filter(df)
    if len(df) == 0:
        st.info("No matches in this league selection."); return
    s = league_summary(df)
    st.json(s)
    st.subheader("Table")
    st.dataframe(league_table(df), width='stretch')
    st.subheader("Recent matches")
    st.dataframe(df.sort_values("date").tail(20)[["date", "league", "home_team", "away_team", "home_goals", "away_goals"]],
                 width='stretch')
    missing_xg = 1.0
    if "home_xg" in df.columns:
        missing_xg = float(df["home_xg"].isna().mean())
    st.caption(f"xG missing rate in selection: {missing_xg:.0%} (missing values are left missing, never imputed as real data).")
