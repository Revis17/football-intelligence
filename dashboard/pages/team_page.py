import streamlit as st
from analysis.form_analysis import head_to_head
from analysis.team_analysis import team_summary
from dashboard import charts
from dashboard.pages.common import team_selectors
from models.elo import EloSystem


def render(df):
    st.header("👥 Team Analysis")
    if df is None or len(df) == 0:
        st.info("Load data first (Historical Database page).")
        return
    home, away = team_selectors(df, key_prefix="ta_")
    elo = EloSystem().fit(df)
    for team in [home, away]:
        if not team:
            continue
        s = team_summary(df, team, elo=elo)
        st.subheader(team)
        if s.get("played", 0) == 0:
            st.write("No matches for this team in loaded data."); continue
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Played", s["played"]); c2.metric("GF avg", f"{s['gf_avg']:.2f}")
        c3.metric("GA avg", f"{s['ga_avg']:.2f}"); c4.metric("Elo", f"{s['elo']:.0f}" if s["elo"] else "—")
        st.write(f"Form last 5: **{s['form5']['form'] or '—'}** ({s['form5']['points']} pts) · "
                 f"last 10: **{s['form10']['form'] or '—'}** ({s['form10']['points']} pts)")
        st.write(f"Home: {s['home']}  \nAway: {s['away']}")
        st.write(f"xG avg: {s['xg_avg']} · xGA avg: {s['xga_avg']} ({s['xg_note']})")
        st.write(f"Rest days (to today): {s['rest_days']} · Matches last 14d: {s['matches_last_14d']}")
        st.caption("Injury/suspension info is shown only if present in a verified data source — none is loaded, so none is assumed.")
        st.plotly_chart(charts.team_goals_trend(df, team), width='stretch')
    if home and away:
        st.subheader("Head-to-head (context only)")
        st.json(head_to_head(df, home, away))
