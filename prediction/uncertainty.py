"""Uncertainty, data-reliability classification and explanation factors.

Confidence here means *data/model reliability* — it is explicitly NOT
the probability that a prediction is correct.
"""
from __future__ import annotations

import math

import numpy as np


def entropy(probs: list[float]) -> float:
    """Shannon entropy (nats) of a probability distribution."""
    p = np.array([x for x in probs if x > 0], dtype=float)
    return float(-np.sum(p * np.log(p)))


def lambda_confidence_interval(lam: float, n_matches: int, z: float = 1.96) -> tuple[float, float]:
    """Normal approx SE for a mean-goal rate: sqrt(lam/n)."""
    if n_matches <= 0:
        return (0.05, 5.0)
    se = math.sqrt(max(lam, 0.01) / n_matches)
    return (max(0.05, lam - z * se), min(5.0, lam + z * se))


def classify_reliability(n_home: int, n_away: int, xg_coverage: float = 0.0,
                         model_agreement: float | None = None,
                         validation_logloss: float | None = None,
                         completeness: float = 1.0) -> dict:
    """High / Moderate / Low reliability from actual data, not vibes.

    - n_home/n_away: prior matches used for each team's venue split.
    - model_agreement: max pairwise agreement (1 - mean abs diff of
      1X2 vectors) between active models, in [0,1], or None if single model.
    - validation_logloss: out-of-sample log loss if backtested.
    """
    min_n = min(n_home, n_away)
    score = 0.0
    reasons = []
    if min_n >= 15:
        score += 0.40
    elif min_n >= 8:
        score += 0.25; reasons.append(f"Only {min_n} prior venue matches per team (thin split).")
    elif min_n >= 3:
        score += 0.10; reasons.append(f"Very thin history: min {min_n} prior venue matches.")
    else:
        reasons.append("Insufficient per-team history — league prior heavily used.")
    if completeness >= 0.9:
        score += 0.20
    elif completeness >= 0.6:
        score += 0.10; reasons.append("Some required fields are missing.")
    else:
        reasons.append("Substantial missing data.")
    if model_agreement is not None:
        if model_agreement >= 0.85:
            score += 0.25
        elif model_agreement >= 0.65:
            score += 0.12; reasons.append("Active models disagree materially.")
        else:
            reasons.append("Active models strongly disagree — treat probabilities cautiously.")
    else:
        score += 0.10; reasons.append("Single-model prediction (no cross-check).")
    if validation_logloss is not None:
        if validation_logloss <= 1.05:
            score += 0.15
        elif validation_logloss <= 1.25:
            score += 0.07; reasons.append("Out-of-sample log loss is mediocre.")
        else:
            reasons.append("Out-of-sample log loss is poor.")
    if score >= 0.75:
        level = "High data reliability"
    elif score >= 0.45:
        level = "Moderate data reliability"
    else:
        level = "Low data reliability"
    return {"level": level, "score": round(float(score), 3), "reasons": reasons}


def explain_factors(lambda_home: float, lambda_away: float, league_home_avg: float,
                    league_away_avg: float, elo_diff: float | None = None) -> list[str]:
    factors = []
    factors.append(
        f"Expected goals {lambda_home:.2f} (home) vs {lambda_away:.2f} (away); "
        f"league averages are {league_home_avg:.2f} home / {league_away_avg:.2f} away.")
    if lambda_home > lambda_away + 0.3:
        factors.append("Home scoring expectation is materially higher, driven by attack/defence splits.")
    elif lambda_away > lambda_home + 0.3:
        factors.append("Away scoring expectation is materially higher despite home advantage.")
    else:
        factors.append("Scoring expectations are close — draw probability is structurally elevated.")
    if elo_diff is not None:
        factors.append(f"Elo adjusted difference (incl. home advantage): {elo_diff:+.0f} points.")
    total = lambda_home + lambda_away
    if total >= 3.0:
        factors.append(f"High total expectation ({total:.2f} goals) raises Over/BTTS probabilities.")
    elif total <= 2.2:
        factors.append(f"Low total expectation ({total:.2f} goals) raises Under/0-0/1-1 probabilities.")
    return factors
