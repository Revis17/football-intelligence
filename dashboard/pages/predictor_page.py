import pandas as pd
import streamlit as st
from dashboard import charts
from dashboard.components import disclaimer, prob_bars, prob_table, reliability_badge
from dashboard.pages.common import league_filter, make_predictor, team_selectors
from models.machine_learning import available_ml_models


def render(df):
    st.header("🎯 Match Predictor")
    disclaimer()
    if df is None or len(df) == 0:
        st.warning("No data — predictor will fall back to league priors (Low reliability). "
                   "You can still enter manual expected goals below.")
        df = df if df is not None else pd.DataFrame(
            columns=["date", "league", "home_team", "away_team", "home_goals", "away_goals"])
    df, league = league_filter(df)
    home, away = team_selectors(df) if len(df) else (None, None)
    manual_entry = len(df) == 0
    if manual_entry:
        home = st.text_input("Home team", "Home FC")
        away = st.text_input("Away team", "Away FC")
    fixture_date = st.date_input("Match date")
    col1, col2 = st.columns(2)
    with col1:
        use_manual = st.checkbox("Override expected goals manually", value=manual_entry)
        lam_h = st.number_input("Home λ (expected goals)", 0.05, 5.0, 1.45, 0.05) if use_manual else None
        lam_a = st.number_input("Away λ (expected goals)", 0.05, 5.0, 1.10, 0.05) if use_manual else None
    with col2:
        st.markdown("**Optional bookmaker odds (decimal)** — leave blank to skip value analysis")
        o1 = st.number_input("Home odds", 0.0, 100.0, 0.0, 0.01)
        ox = st.number_input("Draw odds", 0.0, 100.0, 0.0, 0.01)
        o2 = st.number_input("Away odds", 0.0, 100.0, 0.0, 0.01)
        ml_name = st.selectbox("ML model (optional)", ["none"] + available_ml_models())
    if st.button("Predict", type="primary"):
        if home == away:
            st.error("Home and away teams must differ.")
            return
        predictor = make_predictor(df, ml_model_name=ml_name)
        odds = {"home": o1, "draw": ox, "away": o2} if o1 > 1 and ox > 1 and o2 > 1 else None
        result = predictor.predict(home, away, fixture_date=fixture_date,
                                   manual_lambda_home=lam_h, manual_lambda_away=lam_a, odds=odds)
        st.session_state["last_prediction"] = result
        st.session_state["last_teams"] = (home, away)
        # persist prediction record
        try:
            from database.db import save_prediction
            save_prediction({"home_team": home, "away_team": away, "league": league,
                             "fixture_date": str(fixture_date), "lambda_home": result["lambda_home"],
                             "lambda_away": result["lambda_away"],
                             "p_home": result["ensemble"]["probabilities"]["home"],
                             "p_draw": result["ensemble"]["probabilities"]["draw"],
                             "p_away": result["ensemble"]["probabilities"]["away"],
                             "model_versions": ",".join(result["ensemble"]["active_models"]),
                             "reliability": result["reliability"]["level"]})
        except Exception as exc:
            st.caption(f"Prediction not saved to DB: {exc}")
    result = st.session_state.get("last_prediction")
    if result:
        _show(result)


def _show(result):
    st.subheader(f"{result['home_team']} vs {result['away_team']}")
    st.write(f"Expected goals: **{result['lambda_home']:.2f} – {result['lambda_away']:.2f}** "
             f"(source: {result['lambda_source']}; prior matches H {result['n_home_prior']} / A {result['n_away_prior']})")
    st.write(f"λ 95% intervals — Home {result['lambda_home_ci'][0]:.2f}–{result['lambda_home_ci'][1]:.2f}, "
             f"Away {result['lambda_away_ci'][0]:.2f}–{result['lambda_away_ci'][1]:.2f}")
    ens = result["ensemble"]
    prob_bars(ens["probabilities"])
    st.plotly_chart(charts.probs_bar(ens["probabilities"]), width='stretch')
    agreement = ens["model_agreement"]
    agreement_str = "n/a" if agreement is None else f"{agreement:.2f}"
    st.caption(f"Ensemble models: {', '.join(ens['active_models'])} · weights basis: {ens['weight_basis']} · "
               f"weights: { {k: round(v, 3) for k, v in ens['weights'].items()} } · "
               f"agreement: {agreement_str}")
    if result.get("ml_note"):
        st.caption(result["ml_note"])
    reliability_badge(result["reliability"])
    st.subheader("Key statistical factors")
    for f in result["factors"]:
        st.write(f"- {f}")
    mk = result["markets"]
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Goals markets")
        prob_table([(f"Over {l}", v) for l, v in mk["over"].items()] +
                   [("BTTS Yes", mk["btts_yes"]), ("BTTS No", mk["btts_no"])])
    with c2:
        st.subheader("Most likely correct scores")
        prob_table([(f"{h}-{a}", p) for h, a, p in mk["top_scores"][:8]])
    st.plotly_chart(charts.score_heatmap(result["score_matrix"], result["home_team"], result["away_team"]), width='stretch')
    if result.get("half_time"):
        ht = result["half_time"]
        st.subheader("Half-time (from observed HT data)")
        prob_table([(f"HT {k}", ht[k]) for k in ["ht_home_win", "ht_draw", "ht_away_win", "ht_over_05", "ht_over_15", "ht_btts_yes"]])
    else:
        st.caption("Half-time markets not shown: no sufficient half-time data in the loaded dataset.")
    if result.get("odds_analysis") and result["odds_analysis"].get("available"):
        oa = result["odds_analysis"]
        st.subheader(f"Odds value analysis (overround {oa['overround']:.1%})")
        st.table([{k: (f"{v:.1%}" if isinstance(v, float) and "prob" in k or k == "expected_value_per_unit" else v)
                   for k, v in row.items()} for row in oa["rows"]])
        st.caption(oa["limitations"])
        st.caption("Positive expected value is a long-run expectation, never a guaranteed profit.")
