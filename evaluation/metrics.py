"""Classification metrics for 3-class 1X2 forecasts (from scratch, tested)."""
from __future__ import annotations

import numpy as np


def _validate(y_true, y_prob):
    y_true = np.asarray(y_true, dtype=int)
    y_prob = np.asarray(y_prob, dtype=float)
    if len(y_true) == 0:
        raise ValueError("empty evaluation set")
    if y_prob.shape != (len(y_true), 3):
        raise ValueError(f"y_prob must be (n,3), got {y_prob.shape}")
    return y_true, y_prob


def accuracy(y_true, y_prob) -> float:
    y_true, y_prob = _validate(y_true, y_prob)
    return float(np.mean(np.argmax(y_prob, axis=1) == y_true))


def log_loss(y_true, y_prob, eps: float = 1e-15) -> float:
    y_true, y_prob = _validate(y_true, y_prob)
    p = np.clip(y_prob[np.arange(len(y_true)), y_true], eps, 1.0)
    return float(-np.mean(np.log(p)))


def brier_score(y_true, y_prob) -> float:
    """Multiclass Brier: mean sum_k (p_k - 1[y=k])^2."""
    y_true, y_prob = _validate(y_true, y_prob)
    onehot = np.eye(3)[y_true]
    return float(np.mean(np.sum((y_prob - onehot) ** 2, axis=1)))


def ranked_probability_score(y_true, y_prob) -> float:
    """RPS for ordinal outcomes (away<draw<home ordering reversed here:
    classes are 0=home win,1=draw,2=away win — treated as ordered
    home->draw->away, so the cumulative formula uses that order)."""
    y_true, y_prob = _validate(y_true, y_prob)
    onehot = np.eye(3)[y_true]
    cum_p = np.cumsum(y_prob, axis=1)[:, :-1]
    cum_o = np.cumsum(onehot, axis=1)[:, :-1]
    return float(np.mean(np.sum((cum_p - cum_o) ** 2, axis=1)))


def precision_recall(y_true, y_prob) -> dict:
    y_true, y_prob = _validate(y_true, y_prob)
    pred = np.argmax(y_prob, axis=1)
    out = {}
    names = ["home", "draw", "away"]
    for c in range(3):
        tp = int(np.sum((pred == c) & (y_true == c)))
        fp = int(np.sum((pred == c) & (y_true != c)))
        fn = int(np.sum((pred != c) & (y_true == c)))
        precision = tp / (tp + fp) if (tp + fp) else 0.0
        recall = tp / (tp + fn) if (tp + fn) else 0.0
        out[names[c]] = {"precision": float(precision), "recall": float(recall), "support": int(np.sum(y_true == c))}
    return out


def confusion_matrix(y_true, y_prob) -> np.ndarray:
    y_true, y_prob = _validate(y_true, y_prob)
    pred = np.argmax(y_prob, axis=1)
    cm = np.zeros((3, 3), dtype=int)
    for t, p in zip(y_true, pred):
        cm[t, p] += 1
    return cm
