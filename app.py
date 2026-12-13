"""Football Intelligence & Probability Engine — Streamlit entry point.

Run:  python -m streamlit run app.py
All predictions are statistical probabilities, never guaranteed results.
"""
import logging
import sys
from pathlib import Path

# allow `python -m streamlit run app.py` from the project root and elsewhere
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd
import streamlit as st

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except Exception:
    pass

from dashboard.components import synthetic_banner
from dashboard.pages import (correct_score_page, dashboard_page, database_page, goals_page,
                             league_page, model_performance_page, predictor_page, settings_page,
                             team_page)
from database.db import init_db, load_matches

st.set_page_config(page_title="Football Intelligence Engine", page_icon="⚽", layout="wide")

st.markdown("""
<style>
.stApp { background-color: #0e1117; }
[data-testid="stSidebar"] { background-color: #161b22; }
</style>
""", unsafe_allow_html=True)

PAGES = {
    "Dashboard": dashboard_page.render,
    "Match Predictor": predictor_page.render,
    "Team Analysis": team_page.render,
    "League Analysis": league_page.render,
    "Correct Score Explorer": correct_score_page.render,
    "Goals Probability": goals_page.render,
    "Model Performance": model_performance_page.render,
    "Historical Database": database_page.render,
    "Settings": settings_page.render,
}


def load_default_data() -> pd.DataFrame:
    init_db()
    df = load_matches()
    if df is None or len(df) == 0:
        demo_path = ROOT / "data" / "raw" / "sample_synthetic_matches.csv"
        if demo_path.exists():
            try:
                from data_collection.csv_importer import import_csv
                from data_collection.preprocessing import clean_matches
                demo = clean_matches(import_csv(str(demo_path)))
                from database.db import insert_matches
                insert_matches(demo)
                df = load_matches()
            except Exception as exc:
                logging.warning("Could not auto-load demo data: %s", exc)
    return df if df is not None else pd.DataFrame()


def main():
    st.title("⚽ Football Intelligence & Probability Engine")
    st.caption("Statistical probabilities from historical data — estimates only, never guaranteed outcomes.")
    if "df" not in st.session_state or st.session_state.get("df") is None:
        try:
            st.session_state["df"] = load_default_data()
        except Exception as exc:
            st.error(f"Database initialisation failed: {exc}")
            st.session_state["df"] = pd.DataFrame()
    df = st.session_state["df"]
    synthetic_banner(df)
    with st.sidebar:
        st.markdown("## Navigation")
        page = st.radio("Go to:", list(PAGES.keys()), label_visibility="collapsed")
        st.divider()
        if df is not None and len(df):
            st.metric("Matches loaded", len(df))
            if "is_synthetic" in df.columns and bool(df["is_synthetic"].any()):
                st.warning("Includes SYNTHETIC demo data")
        else:
            st.info("No data loaded yet")
        st.caption("Probabilities ≠ certainty. See Mission notes in README.")
    try:
        PAGES[page](df)
    except Exception as exc:
        st.error(f"Page error: {exc}")
        logging.exception("Page %s failed", page)


if __name__ == "__main__":
    main()
