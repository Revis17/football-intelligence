import streamlit as st
import pandas as pd
from analysis.league_analysis import league_summary, league_table
from dashboard import charts
from data_collection.preprocessing import team_list


def render(df):
    st.header("📊 Dashboard")
    if df is None or len(df) == 0:
        st.info("No match data loaded yet. Go to **Historical Database** to import a CSV, "
                "add matches manually, or load the clearly-marked synthetic demo dataset.")
        return
    s = league_summary(df)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Matches", s.get("matches", 0))
    c2.metric("Avg total goals", f"{s.get('avg_total_goals', 0):.2f}")
    c3.metric("Home win %", f"{s.get('home_win_pct', 0):.1%}")
    c4.metric("BTTS %", f"{s.get('btts_pct', 0):.1%}")
    st.subheader("League table (loaded data)")
    st.dataframe(league_table(df), width='stretch')
    teams = team_list(df)
    if teams:
        team = st.selectbox("Team goals trend", teams)
        st.plotly_chart(charts.team_goals_trend(df, team), width='stretch')
    st.caption(f"Teams: {len(teams)} · Leagues: {', '.join(sorted(df['league'].astype(str).unique())) if 'league' in df else '—'}")
