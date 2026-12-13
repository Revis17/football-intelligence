"""Ensemble of 1X2 probabilities.

Weights are derived from validated out-of-sample log loss
(w_i ∝ 1/logloss_i) when validation scores are supplied; equal weights
are an explicit fallback and are reported as such. Individual models
can be disabled.
"""
from __future__ import annotations

import numpy as np

ORDER = ["home", "draw", "away"]


def compute_weights(model_logloss: dict[str, float], disabled: set[str] | None = None) -> dict[str, float]:
    disabled = disabled or set()
    active = {k: v for k, v in model_logloss.items() if k not in disabled and v is not None and v > 0}
    if not active:
        return {}
    inv = {k: 1.0 / max(v, 1e-6) for k, v in active.items()}
    total = sum(inv.values())
    return {k: v / total for k, v in inv.items()}


def combine(probs_by_model: dict[str, dict[str, float]],
            weights: dict[str, float] | None = None,
            disabled: set[str] | None = None) -> dict:
    disabled = disabled or set()
    active = {k: v for k, v in probs_by_model.items() if k not in disabled}
    if not active:
        raise ValueError("no active models to combine")
    if weights:
        w = {k: weights.get(k, 0.0) for k in active}
        if sum(w.values()) <= 0:
            weights = None
    if not weights:
        w = {k: 1.0 / len(active) for k in active}
        weight_basis = "equal weights (no validation log-loss supplied)"
    else:
        weight_basis = "inverse out-of-sample log-loss weights"
        s = sum(w.values()); w = {k: v / s for k, v in w.items()}
    out = {label: float(sum(w[k] * active[k][label] for k in active)) for label in ORDER}
    total = sum(out.values())
    out = {k: v / total for k, v in out.items()}
    # model agreement: 1 - mean pairwise L1/2 distance between 1X2 vectors
    keys = list(active)
    if len(keys) > 1:
        dists = []
        for i in range(len(keys)):
            for j in range(i + 1, len(keys)):
                a = [active[keys[i]][l] for l in ORDER]
                b = [active[keys[j]][l] for l in ORDER]
                dists.append(0.5 * sum(abs(x - y) for x, y in zip(a, b)))
        agreement = float(max(0.0, 1.0 - np.mean(dists)))
    else:
        agreement = None
    return {"probabilities": out, "weights": w, "weight_basis": weight_basis,
            "model_agreement": agreement, "active_models": keys}
