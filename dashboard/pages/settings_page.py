import os
import streamlit as st
from data_collection.api_client import fetch_matches_v4, fetch_odds_placeholder
from database.db import backup_db, init_db


def render(df):
    st.header("⚙️ Settings")
    init_db()
    s = st.session_state.get("settings", {"rho": -0.10, "half_life_days": 365.0, "use_xg": True, "max_goals": 10})
    st.subheader("Model settings")
    rho = st.slider("Dixon-Coles rho (low-score dependence)", -0.30, 0.10, float(s["rho"]), 0.01,
                    help="Typically around -0.10. Reported with every prediction.")
    half_life = st.number_input("Form half-life (days, time weighting)", 30, 2000, int(s["half_life_days"]), 30)
    use_xg = st.checkbox("Prefer xG/xGA when coverage is sufficient", bool(s["use_xg"]))
    max_goals = st.slider("Score matrix size (max goals per team)", 6, 12, int(s["max_goals"]))
    disabled = st.multiselect("Disable ensemble models", ["dixon_coles", "elo", "machine_learning"],
                              default=st.session_state.get("disabled_models", []))
    if st.button("Save settings"):
        st.session_state["settings"] = {"rho": rho, "half_life_days": float(half_life),
                                        "use_xg": use_xg, "max_goals": int(max_goals)}
        st.session_state["disabled_models"] = disabled
        st.session_state.pop("last_prediction", None)
        st.success("Settings saved for this session.")
    st.subheader("API configuration (keys via .env / environment only)")
    st.write(f"FOOTBALL_DATA_API_KEY set: {'yes' if os.environ.get('FOOTBALL_DATA_API_KEY') else 'no'}")
    st.write(f"ODDS_API_KEY set: {'yes' if os.environ.get('ODDS_API_KEY') else 'no'}")
    st.caption("Copy .env.example to .env and fill keys there. Keys are never hard-coded or stored in this app.")
    from data_collection.api_client import fetch_competition
    from data_collection.european_leagues import api_competitions
    api_options = api_competitions()
    chosen = st.selectbox("European competition to fetch (API)",
                          [c["name"] for c in api_options],
                          help="UCL / UEL / UECL / top leagues and second tiers with a registered API code.")
    if st.button("Fetch matches from API (requires key)"):
        try:
            fetched = fetch_competition(chosen)
        except Exception as exc:
            st.error(f"API fetch failed: {exc}")
            fetched = None
        if fetched is not None and len(fetched):
            from data_collection.preprocessing import clean_matches as _clean
            from database.db import insert_matches
            st.success(str(insert_matches(_clean(fetched))))
            st.session_state["df"] = __import__("database.db", fromlist=["load_matches"]).load_matches()
            st.rerun()
        elif fetched is not None:
            st.info("No API key configured — nothing fetched, nothing fabricated.")
    st.json(fetch_odds_placeholder())
    st.subheader("Maintenance")
    if st.button("Back up database now"):
        st.success(f"Backup: {backup_db()}")
    st.caption("Run with:  python -m streamlit run app.py")
