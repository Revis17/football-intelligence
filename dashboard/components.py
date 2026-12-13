"""Reusable Streamlit components."""
from __future__ import annotations

import streamlit as st


def reliability_badge(reliability: dict):
    level = reliability.get("level", "")
    css_class = {"High data reliability": "fi-badge-high", "Moderate data reliability": "fi-badge-moderate",
                 "Low data reliability": "fi-badge-low"}.get(level, "fi-badge-moderate")
    dot = {"High data reliability": "●", "Moderate data reliability": "●",
           "Low data reliability": "●"}.get(level, "●")
    st.markdown(f'<span class="fi-badge {css_class}">{dot} {level} · score {reliability.get("score", "?")}</span>',
                unsafe_allow_html=True)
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


def prob_bars(probs: dict):
    """Premium 1X2 probability bars (home/draw/away) as styled HTML."""
    rows = ""
    for label, key, cls in [("🏠 Home", "home", "fi-pb-home"), ("🤝 Draw", "draw", "fi-pb-draw"),
                            ("✈️ Away", "away", "fi-pb-away")]:
        pct = float(probs.get(key, 0.0)) * 100
        rows += (f'<div class="fi-pb-row"><div class="fi-pb-label">{label}</div>'
                 f'<div class="fi-pb-track"><div class="fi-pb-fill {cls}" style="width:{pct:.1f}%"></div></div>'
                 f'<div class="fi-pb-val">{pct:.1f}%</div></div>')
    st.markdown(rows, unsafe_allow_html=True)
