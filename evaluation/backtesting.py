"""Chronological backtesting. Models are evaluated ONLY on matches after
their training window — never on training data."""
from __future__ import annotations

import numpy as np
import pandas as pd

from evaluation import metrics


def _y(row) -> int:
    return 0 if row["home_goals"] > row["away_goals"] else (2 if row["away_goals"] > row["home_goals"] else 1)


def backtest_score_model(df: pd.DataFrame, method: str = "dixon_coles", rho: float = -0.10,
                         min_train: int = 30) -> dict:
    """Expanding window: lambdas for match i use only matches < i.
    Evaluates 1X2 probabilities from the score matrix."""
    if df is None or len(df) == 0:
        return {"n": 0, "message": "no data"}
    from models.strength import estimate_lambdas
    from prediction.probability_engine import markets_from_matrix
    from prediction.score_matrix import build_score_matrix

    d = df.sort_values("date").reset_index(drop=True)
    ys, probs, idxs = [], [], []
    for i in range(len(d)):
        if i < min_train:
            continue
        prior = d.iloc[:i]
        row = d.iloc[i]
        est = estimate_lambdas(prior, str(row["home_team"]), str(row["away_team"]),
                               reference=row["date"])
        matrix = build_score_matrix(est["lambda_home"], est["lambda_away"], method=method, rho=rho)
        mk = markets_from_matrix(matrix)
        ys.append(_y(row))
        probs.append([mk["home_win"], mk["draw"], mk["away_win"]])
        idxs.append(i)
    if not ys:
        return {"n": 0, "message": f"need at least {min_train} prior matches"}
    ys = np.array(ys); probs = np.array(probs)
    return {
        "n": int(len(ys)),
        "accuracy": metrics.accuracy(ys, probs),
        "log_loss": metrics.log_loss(ys, probs),
        "brier": metrics.brier_score(ys, probs),
        "rps": metrics.ranked_probability_score(ys, probs),
        "precision_recall": metrics.precision_recall(ys, probs),
        "confusion_matrix": metrics.confusion_matrix(ys, probs),
        "y_true": ys, "y_prob": probs, "test_indices": idxs,
        "method": method,
    }


def backtest_ml(df: pd.DataFrame, model_name: str = "random_forest",
                train_fraction: float = 0.8) -> dict:
    """Chronological split (not shuffled): train on the first
    `train_fraction` of feature rows, test on the remainder."""
    from models.machine_learning import LABELS, build_features, make_model

    X, y, dates = build_features(df)
    if len(X) < 40 or len(set(y)) < 3:
        return {"n": 0, "model": model_name, "message": "insufficient history for ML backtest"}
    split = int(len(X) * train_fraction)
    Xtr, Xte = X.iloc[:split], X.iloc[split:]
    ytr, yte = y[:split], y[split:]
    if len(set(ytr)) < 3:
        return {"n": 0, "model": model_name, "message": "training window lacks all classes"}
    model = make_model(model_name)
    model.fit(Xtr, ytr)
    raw = model.predict_proba(Xte)
    probs = np.zeros((len(yte), 3))
    for j, cls in enumerate(model.classes_):
        probs[:, int(cls)] = raw[:, j]
    return {
        "n": int(len(yte)), "model": model_name,
        "accuracy": metrics.accuracy(yte, probs),
        "log_loss": metrics.log_loss(yte, probs),
        "brier": metrics.brier_score(yte, probs),
        "rps": metrics.ranked_probability_score(yte, probs),
        "precision_recall": metrics.precision_recall(yte, probs),
        "confusion_matrix": metrics.confusion_matrix(yte, probs),
        "y_true": yte, "y_prob": probs,
        "train_end_date": str(dates.iloc[split - 1]) if len(dates) > split else None,
        "test_start_date": str(dates.iloc[split]) if len(dates) > split else None,
    }
