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

PREMIUM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"] { font-family: 'Inter', -apple-system, 'Segoe UI', Roboto, sans-serif; }
.stApp {
  background:
    radial-gradient(900px 500px at 85% -10%, rgba(124,108,255,.14), transparent 60%),
    radial-gradient(800px 450px at -10% 110%, rgba(34,211,238,.08), transparent 60%),
    #0B0E17;
  color: #E6EAF2;
}
footer { display: none !important; }
#MainMenu { visibility: hidden; }
[data-testid="stHeader"] { background: transparent; }
::-webkit-scrollbar { width: 8px; height: 8px; }
::-webkit-scrollbar-thumb { background: rgba(148,163,184,.35); border-radius: 8px; }
::-webkit-scrollbar-track { background: transparent; }
h1, h2, h3 { font-weight: 700; letter-spacing: -.01em; }
[data-testid="stHeader"] h2, .stMarkdown h2 { color: #E6EAF2; }

/* ---- hero banner ---- */
.fi-hero { display:flex; align-items:center; gap:18px; padding:20px 24px; margin-bottom:18px;
  border-radius:20px; border:1px solid rgba(148,163,184,.18);
  background: linear-gradient(135deg, rgba(124,108,255,.16), rgba(34,211,238,.07) 55%, rgba(255,255,255,.03));
  box-shadow: 0 12px 40px rgba(0,0,0,.35); }
.fi-logo { width:58px; height:58px; flex:0 0 58px; border-radius:18px; display:flex; align-items:center; justify-content:center;
  font-size:30px; background: linear-gradient(135deg,#7C6CFF,#22D3EE); box-shadow: 0 8px 24px rgba(124,108,255,.45); }
.fi-hero-title { font-size:27px; font-weight:800; line-height:1.1;
  background: linear-gradient(90deg,#fff,#A5B4FC 55%,#67E8F9); -webkit-background-clip:text; background-clip:text; color:transparent; }
.fi-hero-sub { color:#9AA5BC; font-size:13px; margin-top:4px; }
.fi-pills { margin-left:auto; display:flex; gap:8px; flex-wrap:wrap; }
.fi-pill { padding:6px 12px; border-radius:999px; font-size:12px; font-weight:600; color:#C7CEDD;
  background: rgba(255,255,255,.05); border:1px solid rgba(148,163,184,.22); }

/* ---- sidebar ---- */
[data-testid="stSidebar"] { background: linear-gradient(180deg,#0E1222,#0B0E17); border-right:1px solid rgba(148,163,184,.14); }
[data-testid="stSidebar"] [data-testid="stRadio"] label {
  padding:9px 12px; margin:2px 0; border-radius:11px; color:#A8B2C6; font-weight:500; transition:all .15s; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover { background:rgba(255,255,255,.05); color:#fff; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {
  background: linear-gradient(90deg, rgba(124,108,255,.85), rgba(34,211,238,.65)); color:#fff; font-weight:700;
  box-shadow: 0 6px 18px rgba(124,108,255,.35); }
.fi-brand { display:flex; align-items:center; gap:10px; padding:6px 4px 14px; }
.fi-brand-badge { width:36px; height:36px; border-radius:11px; display:flex; align-items:center; justify-content:center; font-size:19px;
  background: linear-gradient(135deg,#7C6CFF,#22D3EE); }
.fi-brand-name { font-weight:800; font-size:15px; color:#fff; line-height:1.15; }
.fi-brand-sub { font-size:11px; color:#8B93A7; }

/* ---- metric cards ---- */
[data-testid="stMetric"] { background: linear-gradient(160deg, rgba(255,255,255,.06), rgba(255,255,255,.015));
  border:1px solid rgba(148,163,184,.16); border-radius:16px; padding:14px 16px;
  box-shadow: 0 8px 28px rgba(0,0,0,.28); }
[data-testid="stMetricLabel"] p { color:#8B93A7 !important; text-transform:uppercase; letter-spacing:.08em; font-size:11px !important; font-weight:600; }
[data-testid="stMetricValue"] { color:#fff !important; font-weight:800; }

/* ---- buttons & inputs ---- */
.stButton > button { border-radius:12px; font-weight:600; border:1px solid rgba(148,163,184,.25);
  background: rgba(255,255,255,.04); color:#E6EAF2; transition:all .15s; }
.stButton > button:hover { border-color:rgba(165,180,252,.6); color:#fff; transform:translateY(-1px); }
.stButton > button[kind="primary"] { background: linear-gradient(90deg,#7C6CFF,#06B6D4); border:none; color:#fff;
  box-shadow: 0 8px 22px rgba(124,108,255,.35); }
.stButton > button[kind="primary"]:hover { filter:brightness(1.12); color:#fff; }
[data-testid="stTextInput"] input, [data-testid="stNumberInput"] input,
[data-testid="stDateInput"] input { background:#12172B; border:1px solid rgba(148,163,184,.25); border-radius:11px; color:#E6EAF2; }
[data-baseweb="select"] > div { background:#12172B !important; border:1px solid rgba(148,163,184,.25) !important; border-radius:11px !important; color:#E6EAF2; }

/* ---- containers ---- */
[data-testid="stExpander"] { border:1px solid rgba(148,163,184,.16); border-radius:14px; background:rgba(255,255,255,.02); }
[data-testid="stAlert"] { border-radius:13px; }
[data-testid="stTable"] { border-radius:14px; overflow:hidden; border:1px solid rgba(148,163,184,.16); }
[data-testid="stTable"] thead th { background:#171E33; color:#C7CEDD; }
[data-testid="stTabs"] [role="tab"] { padding:10px 16px; font-weight:600; }
[data-testid="stTabs"] [role="tab"][aria-selected="true"] { color:#A5B4FC; box-shadow: inset 0 -3px 0 #7C6CFF; }
hr { border-color: rgba(148,163,184,.15) !important; }

/* ---- reliability badge & probability bars ---- */
.fi-badge { display:inline-block; padding:7px 14px; border-radius:999px; font-size:13px; font-weight:700; margin:6px 0 2px; }
.fi-badge-high { background:rgba(52,211,153,.14); color:#6EE7B7; border:1px solid rgba(52,211,153,.4); }
.fi-badge-moderate { background:rgba(251,191,36,.12); color:#FCD34D; border:1px solid rgba(251,191,36,.4); }
.fi-badge-low { background:rgba(251,113,133,.12); color:#FDA4AF; border:1px solid rgba(251,113,133,.4); }
.fi-pb-row { display:flex; align-items:center; gap:12px; margin:7px 0; }
.fi-pb-label { width:92px; font-size:13px; font-weight:600; color:#C7CEDD; }
.fi-pb-track { flex:1; height:11px; border-radius:999px; background:rgba(255,255,255,.06); overflow:hidden; }
.fi-pb-fill { height:100%; border-radius:999px; box-shadow: inset 0 1px 0 rgba(255,255,255,.35); }
.fi-pb-val { width:52px; text-align:right; font-weight:700; color:#fff; font-variant-numeric:tabular-nums; }
.fi-pb-home { background:linear-gradient(90deg,#6366F1,#818CF8); }
.fi-pb-draw { background:linear-gradient(90deg,#64748B,#94A3B8); }
.fi-pb-away { background:linear-gradient(90deg,#F43F5E,#FB7185); }
</style>
"""
st.markdown(PREMIUM_CSS, unsafe_allow_html=True)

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
    if "df" not in st.session_state or st.session_state.get("df") is None:
        try:
            st.session_state["df"] = load_default_data()
        except Exception as exc:
            st.error(f"Database initialisation failed: {exc}")
            st.session_state["df"] = pd.DataFrame()
    df = st.session_state["df"]

    n_matches = len(df) if df is not None else 0
    n_leagues = int(df["league"].nunique()) if df is not None and len(df) and "league" in df.columns else 0
    st.markdown(
        f"""<div class="fi-hero">
          <div class="fi-logo">⚽</div>
          <div>
            <div class="fi-hero-title">Football Intelligence</div>
            <div class="fi-hero-sub">Probability Engine · statistical estimates from real history — never guaranteed outcomes</div>
          </div>
          <div class="fi-pills">
            <span class="fi-pill">🏆 {n_leagues} leagues</span>
            <span class="fi-pill">📊 {n_matches:,} matches</span>
            <span class="fi-pill">🔒 local &amp; private</span>
          </div>
        </div>""",
        unsafe_allow_html=True,
    )
    synthetic_banner(df)
    with st.sidebar:
        st.markdown(
            """<div class="fi-brand"><div class="fi-brand-badge">⚽</div>
               <div><div class="fi-brand-name">Football Intelligence</div>
               <div class="fi-brand-sub">PROBABILITY ENGINE</div></div></div>""",
            unsafe_allow_html=True,
        )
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
