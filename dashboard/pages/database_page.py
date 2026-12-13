import pandas as pd
import streamlit as st
from data_collection.csv_importer import import_csv
from data_collection.data_validation import MatchRecord
from data_collection.preprocessing import clean_matches
from database.db import backup_db, init_db, insert_matches, load_matches


def render(df):
    st.header("🗄️ Historical Database")
    st.caption("Matches are stored in SQLite with duplicate protection on (date, home, away, league). "
               "Synthetic demo rows are flagged and never indistinguishable from real records.")
    init_db()
    st.subheader("Import CSV")
    uploaded = st.file_uploader("CSV with at least date, home_team, away_team, home_goals, away_goals "
                                "(aliases like FTHG/FTAG accepted)", type=["csv"])
    if uploaded is not None and st.button("Import & store"):
        try:
            imported = clean_matches(import_csv(uploaded))
            stats = insert_matches(imported)
            st.success(f"Inserted {stats['inserted']} new matches, skipped {stats['duplicates']} duplicates.")
            st.session_state["df"] = load_matches()
            st.rerun()
        except Exception as exc:
            st.error(f"Import failed: {exc}")
    st.subheader("Load synthetic demo dataset")
    st.warning("The demo dataset is SYNTHETIC — generated results for workflow testing only, "
               "clearly flagged is_synthetic=true in the file and database.")
    if st.button("Load data/raw/sample_synthetic_matches.csv into DB"):
        try:
            demo = clean_matches(import_csv("data/raw/sample_synthetic_matches.csv"))
            stats = insert_matches(demo)
            st.success(f"Demo: inserted {stats['inserted']}, duplicates {stats['duplicates']}.")
            st.session_state["df"] = load_matches()
            st.rerun()
        except Exception as exc:
            st.error(f"Could not load demo dataset: {exc}")
    st.subheader("Manual match entry")
    with st.form("manual_match"):
        c1, c2, c3 = st.columns(3)
        mdate = c1.date_input("Date")
        league = c2.text_input("League", "Demo League")
        home = c1.text_input("Home team"); away = c2.text_input("Away team")
        hg = c3.number_input("Home goals", 0, 20, 0); ag = c3.number_input("Away goals", 0, 20, 0)
        submitted = st.form_submit_button("Add match")
    if submitted:
        try:
            rec = MatchRecord(date=mdate, league=league, home_team=home, away_team=away,
                              home_goals=int(hg), away_goals=int(ag), data_source="manual")
            stats = insert_matches(pd.DataFrame([rec.model_dump()]))
            st.success(f"Inserted={stats['inserted']} duplicates_skipped={stats['duplicates']}")
            st.session_state["df"] = load_matches()
            st.rerun()
        except Exception as exc:
            st.error(f"Validation failed: {exc}")
    st.subheader("Database backup")
    if st.button("Create local backup"):
        st.success(f"Backup written to {backup_db()}")
    st.subheader("European competitions (UCL · UEL · UECL · top leagues · all European leagues)")
    from data_collection.european_leagues import CATEGORY_LABELS, COMPETITIONS
    current = st.session_state.get("df", df)
    counts = {}
    if current is not None and len(current) and "league" in current.columns:
        counts = current["league"].astype(str).value_counts().to_dict()
    for category, label in CATEGORY_LABELS.items():
        with st.expander(label):
            rows = []
            for key, e in COMPETITIONS.items():
                if e["category"] != category:
                    continue
                rows.append({
                    "Competition": e["name"], "Country": e["country"],
                    "Matches in DB": int(counts.get(e["name"], 0)),
                    "CSV Div code": e["div_code"] or "see country page",
                    "API code": e["api_code"] or "—",
                    "Status": "✅ loaded" if counts.get(e["name"], 0) else "download CSV & import ↑",
                })
            st.table(rows)
    st.caption("CSV route: download a league file in your browser from football-data.co.uk "
               "(country pages, free for personal prediction use; Div codes like E0/SP1 are "
               "auto-mapped to league names on import). API route: set FOOTBALL_DATA_API_KEY "
               "in .env, then fetch UCL/UEL/UECL/top leagues on the Settings page. "
               "Imported leagues appear everywhere automatically (predictor/team/league dropdowns).")
    st.subheader("Stored matches")
    current = st.session_state.get("df", df)
    if current is not None and len(current):
        show = current[["date", "league", "home_team", "away_team", "home_goals", "away_goals"]].copy()
        if "is_synthetic" in current.columns:
            show["synthetic"] = current["is_synthetic"]
        st.dataframe(show.sort_values("date"), width='stretch', height=400)
        st.caption(f"{len(current)} matches in database")
    else:
        st.info("Database is empty.")
