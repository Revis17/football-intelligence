"""Calibration: reliability bins for the predicted class probability."""
from __future__ import annotations

import numpy as np
import pandas as pd


def calibration_table(y_true, y_prob, n_bins: int = 10) -> pd.DataFrame:
    y_true = np.asarray(y_true, dtype=int); y_prob = np.asarray(y_prob, dtype=float)
    conf = y_prob.max(axis=1)
    correct = (np.argmax(y_prob, axis=1) == y_true).astype(float)
    bins = np.linspace(0, 1, n_bins + 1)
    rows = []
    for i in range(n_bins):
        mask = (conf >= bins[i]) & (conf < bins[i + 1] if i < n_bins - 1 else conf <= bins[i + 1])
        if mask.sum() == 0:
            continue
        rows.append({"bin_low": bins[i], "bin_high": bins[i + 1], "n": int(mask.sum()),
                     "mean_predicted": float(conf[mask].mean()),
                     "observed_frequency": float(correct[mask].mean())})
    return pd.DataFrame(rows)


def expected_calibration_error(y_true, y_prob, n_bins: int = 10) -> float:
    table = calibration_table(y_true, y_prob, n_bins)
    if len(table) == 0:
        return float("nan")
    return float(np.sum(table["n"] / len(y_true) * np.abs(table["mean_predicted"] - table["observed_frequency"])))
