import streamlit as st
from dashboard import charts
from dashboard.components import prob_table
from dashboard.pages.common import league_filter, make_predictor, team_selectors
from prediction.goals_analysis import total_goals_distribution


def render(df):
    st.header("⚽ Goals Probability")
    result = st.session_state.get("last_prediction")
    if not result:
        if df is None or len(df) == 0:
            st.info("Run a prediction first."); return
        df2, _ = league_filter(df)
        home, away = team_selectors(df2, key_prefix="gl_")
        if st.button("Compute goals probabilities"):
            result = make_predictor(df2).predict(home, away)
            st.session_state["last_prediction"] = result
            st.rerun()
        return
    mk = result["markets"]
    st.subheader(f"{result['home_team']} vs {result['away_team']} — expected total {mk['total_expected_goals']:.2f} goals")
    st.plotly_chart(charts.goals_lines(mk["over"], mk["under"]), width='stretch')
    dist = total_goals_distribution(result["score_matrix"])
    st.plotly_chart(charts.total_goals_bar(dist), width='stretch')
    c1, c2 = st.columns(2)
    with c1:
        prob_table([(f"Over {l}", v) for l, v in mk["over"].items()] +
                   [(f"Under {l}", v) for l, v in mk["under"].items()])
    with c2:
        prob_table([("BTTS Yes", mk["btts_yes"]), ("BTTS No", mk["btts_no"]),
                    ("Exp. home goals", mk["expected_goals_home"]), ("Exp. away goals", mk["expected_goals_away"])])
    if result.get("half_time"):
        ht = result["half_time"]
        st.subheader("First-half goals")
        prob_table([("HT Over 0.5", ht["ht_over_05"]), ("HT Over 1.5", ht["ht_over_15"]), ("HT BTTS Yes", ht["ht_btts_yes"])])
    else:
        st.caption("First-half markets unavailable: insufficient half-time data.")
