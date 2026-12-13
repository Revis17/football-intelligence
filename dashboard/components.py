"""Reusable Streamlit components."""
from __future__ import annotations

import streamlit as st


def reliability_badge(reliability: dict):
    level = reliability.get("level", "")
    color = {"High data reliability": "🟢", "Moderate data reliability": "🟡",
             "Low data reliability": "🔴"}.get(level, "⚪")
    st.markdown(f"**Data reliability:** {color} **{level}** (score {reliability.get('score', '?')})")
    for r in reliability.get("reasons", []):
        st.caption(f"• {r}")
    st.caption("Reliability reflects data availability and model agreement — "
               "it is NOT the probability that a prediction is correct.")


def disclaimer():
    st.info("All outputs are statistical probabilities estimated from available data. "
            "They are not guaranteed outcomes and not betting advice.")


def synthetic_banner(df):
    if df is not None and len(df) and df.get("is_synthetic", False).any() if hasattr(df, "get") else False:
        pass
    try:
        if df is not None and len(df) and "is_synthetic" in df.columns and bool(df["is_synthetic"].any()):
            st.warning("⚠️ Part of the loaded data is marked SYNTHETIC (demo dataset) — "
                       "results are for demonstrating the workflow only and are not real match records.")
    except Exception:
        pass


def prob_table(rows: list[tuple[str, float]]):
    st.table([{"Market": k, "Probability": f"{v:.1%}"} for k, v in rows])
