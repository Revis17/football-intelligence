import streamlit as st
from dashboard import charts
from dashboard.pages.common import league_filter, make_predictor, team_selectors


def render(df):
    st.header("🎲 Correct Score Explorer")
    result = st.session_state.get("last_prediction")
    if not result:
        if df is None or len(df) == 0:
            st.info("Run a prediction on the Match Predictor page first, or load data."); return
        df2, _ = league_filter(df)
        home, away = team_selectors(df2, key_prefix="cs_")
        if st.button("Compute correct-score probabilities"):
            result = make_predictor(df2).predict(home, away)
            st.session_state["last_prediction"] = result
            st.rerun()
        return
    st.subheader(f"{result['home_team']} vs {result['away_team']} — λ {result['lambda_home']:.2f} vs {result['lambda_away']:.2f}")
    st.plotly_chart(charts.score_heatmap(result["score_matrix"], result["home_team"], result["away_team"], max_display=8),
                    width='stretch')
    cs = result["markets"]["correct_score"]
    st.table([{"Score": k, "Probability": f"{v:.2%}"} for k, v in cs.items()])
    st.caption("Rows sorted by probability:")
    st.table([{"Score": f"{h}-{a}", "Probability": f"{p:.2%}"} for h, a, p in result["markets"]["top_scores"]])
