"""Plotly chart builders (dark-theme friendly)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

LAYOUT = dict(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")


def score_heatmap(matrix: np.ndarray, home: str, away: str, max_display: int = 6):
    m = np.asarray(matrix)[: max_display + 1, : max_display + 1]
    fig = go.Figure(data=go.Heatmap(
        z=m, x=list(range(m.shape[1])), y=list(range(m.shape[0])),
        colorscale="Viridis", hovertemplate="Home %{y} - %{x} Away<br>%{z:.2%}<extra></extra>",
        colorbar=dict(title="Probability")))
    fig.update_layout(title=f"Correct-score probabilities — {home} (rows) vs {away} (cols)",
                      xaxis_title=f"{away} goals", yaxis_title=f"{home} goals", **LAYOUT)
    return fig


def probs_bar(probs: dict, title: str = "Match result probabilities (1X2)"):
    labels = ["Home win (1)", "Draw (X)", "Away win (2)"]
    vals = [probs["home"] * 100, probs["draw"] * 100, probs["away"] * 100]
    fig = go.Figure(data=go.Bar(x=labels, y=vals, marker_color=["#4da3ff", "#9aa5b1", "#ff7a59"],
                                text=[f"{v:.1f}%" for v in vals], textposition="outside"))
    fig.update_layout(title=title, yaxis_title="Probability (%)", yaxis=dict(range=[0, max(vals) * 1.25 + 5]), **LAYOUT)
    return fig


def goals_lines(over: dict, under: dict):
    lines = sorted(over.keys())
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[str(l) for l in lines], y=[over[l] * 100 for l in lines],
                             name="Over", mode="lines+markers"))
    fig.add_trace(go.Scatter(x=[str(l) for l in lines], y=[under[l] * 100 for l in lines],
                             name="Under", mode="lines+markers"))
    fig.update_layout(title="Over / Under probabilities by line", yaxis_title="Probability (%)", **LAYOUT)
    return fig


def total_goals_bar(dist: dict[int, float]):
    xs = sorted(dist.keys())
    fig = go.Figure(data=go.Bar(x=[str(x) for x in xs], y=[dist[x] * 100 for x in xs],
                                marker_color="#4da3ff", text=[f"{dist[x]:.1%}" for x in xs], textposition="outside"))
    fig.update_layout(title="Total goals distribution", yaxis_title="Probability (%)", **LAYOUT)
    return fig


def team_goals_trend(df: pd.DataFrame, team: str):
    sub = df[(df["home_team"] == team) | (df["away_team"] == team)].sort_values("date")
    gf, ga = [], []
    for _, r in sub.iterrows():
        if r["home_team"] == team:
            gf.append(r["home_goals"]); ga.append(r["away_goals"])
        else:
            gf.append(r["away_goals"]); ga.append(r["home_goals"])
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=sub["date"], y=gf, name="Goals scored", mode="lines+markers"))
    fig.add_trace(go.Scatter(x=sub["date"], y=ga, name="Goals conceded", mode="lines+markers"))
    fig.update_layout(title=f"{team} — goals scored/conceded by match", **LAYOUT)
    return fig


def calibration_chart(table: pd.DataFrame):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="Perfect calibration",
                             line=dict(dash="dash", color="gray")))
    if len(table):
        fig.add_trace(go.Scatter(x=table["mean_predicted"], y=table["observed_frequency"],
                                 mode="lines+markers", name="Model"))
    fig.update_layout(title="Calibration (predicted vs observed)", **LAYOUT)
    return fig


def model_comparison_bar(results: dict[str, dict]):
    fig = go.Figure()
    for metric, color in [("log_loss", "#ff7a59"), ("brier", "#4da3ff"), ("accuracy", "#3ddc84")]:
        fig.add_trace(go.Bar(name=metric.capitalize(),
                             x=list(results.keys()),
                             y=[results[m].get(metric, np.nan) for m in results],
                             marker_color=color))
    fig.update_layout(title="Model comparison (out-of-sample)", barmode="group", **LAYOUT)
    return fig
