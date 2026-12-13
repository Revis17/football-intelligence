import streamlit as st
import pandas as pd
from dashboard import charts
from evaluation.backtesting import backtest_ml, backtest_score_model
from evaluation.calibration import calibration_table, expected_calibration_error
from models.machine_learning import available_ml_models


def _show_result(name, res):
    if not res or res.get("n", 0) == 0:
        st.warning(f"{name}: {res.get('message', 'insufficient data') if res else 'no result'}")
        return
    st.metric(f"{name} log loss", f"{res['log_loss']:.3f}")
    st.write(f"n={res['n']} · accuracy={res['accuracy']:.1%} · Brier={res['brier']:.3f} · RPS={res['rps']:.3f}")
    st.write("Confusion matrix (rows=true H/D/A, cols=predicted):")
    st.dataframe(pd.DataFrame(res["confusion_matrix"], index=["H", "D", "A"], columns=["H", "D", "A"]))
    table = calibration_table(res["y_true"], res["y_prob"])
    st.caption(f"Expected calibration error: {expected_calibration_error(res['y_true'], res['y_prob']):.3f}")
    st.plotly_chart(charts.calibration_chart(table), width='stretch')


def render(df):
    st.header("📈 Model Performance (chronological backtest)")
    st.caption("Evaluation uses only matches after the training window — never training data. "
               "Probabilities are estimates, not guarantees.")
    if df is None or len(df) < 35:
        st.info("Need at least ~35 historical matches for a meaningful backtest. "
                "Load more data or the synthetic demo dataset.")
        return
    if st.button("Run backtests"):
        with st.spinner("Running expanding-window backtests..."):
            dc = backtest_score_model(df, method="dixon_coles")
            pois = backtest_score_model(df, method="poisson")
            ml_results = {}
            for m in available_ml_models():
                try:
                    ml_results[m] = backtest_ml(df, model_name=m)
                except Exception as exc:
                    ml_results[m] = {"n": 0, "message": str(exc)}
            st.session_state["backtests"] = {"dixon_coles": dc, "poisson": pois, **ml_results}
            # persist headline log losses
            try:
                from database.db import save_evaluation
                for name, res in st.session_state["backtests"].items():
                    if res.get("n", 0):
                        save_evaluation(name, "log_loss", res["log_loss"], res["n"],
                                        notes="chronological backtest from UI")
                        save_evaluation(name, "accuracy", res["accuracy"], res["n"])
            except Exception as exc:
                st.caption(f"Could not persist evaluations: {exc}")
    results = st.session_state.get("backtests")
    if results:
        comparable = {k: v for k, v in results.items() if v.get("n", 0)}
        if comparable:
            st.plotly_chart(charts.model_comparison_bar(comparable), width='stretch')
        for name, res in results.items():
            with st.expander(f"{name} — log loss {res.get('log_loss', float('nan')):.3f}" if res.get("n") else name):
                _show_result(name, res)
    else:
        st.info("Click **Run backtests**.")
