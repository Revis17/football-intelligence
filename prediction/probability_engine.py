"""Turn a score matrix into every prediction market.

All outputs are probabilities in [0,1]. 1X2 sums to 1 by construction
(each cell contributes to exactly one outcome over the renormalised
grid); the discarded tail beyond the grid is reported separately by
the Poisson module when needed.
"""
from __future__ import annotations

import numpy as np


def markets_from_matrix(matrix: np.ndarray) -> dict:
    m = np.asarray(matrix, dtype=float)
    n = m.shape[0]
    idx = np.arange(n)
    home_goals = idx[:, None]   # rows
    away_goals = idx[None, :]   # cols
    total = home_goals + away_goals

    p_home = float(m[home_goals > away_goals].sum())
    p_draw = float(m[home_goals == away_goals].sum())
    p_away = float(m[home_goals < away_goals].sum())

    over = {}
    under = {}
    for line in [0.5, 1.5, 2.5, 3.5, 4.5]:
        over[line] = float(m[total > line].sum())
        under[line] = float(m[total <= line].sum())  # complement of over (line is x.5)

    p_btts_yes = float(m[(home_goals >= 1) & (away_goals >= 1)].sum())

    # correct-score buckets
    scores_want = [(0, 0), (1, 0), (0, 1), (1, 1), (2, 0), (0, 2), (2, 1), (1, 2), (2, 2), (3, 0), (0, 3)]
    correct = {f"{i}-{j}": float(m[i, j]) for i, j in scores_want}
    correct["other"] = float(max(0.0, 1.0 - sum(correct.values())))

    flat = m.ravel()
    order = np.argsort(flat)[::-1]
    top_scores = [(int(k // n), int(k % n), float(flat[k])) for k in order[:10]]

    exp_home = float((m * home_goals).sum())
    exp_away = float((m * away_goals).sum())

    return {
        "home_win": p_home, "draw": p_draw, "away_win": p_away,
        "over": over, "under": under,
        "btts_yes": p_btts_yes, "btts_no": float(1.0 - p_btts_yes),
        "correct_score": correct, "top_scores": top_scores,
        "expected_goals_home": exp_home, "expected_goals_away": exp_away,
        "total_expected_goals": exp_home + exp_away,
    }


def half_time_markets(lambda_home_ht: float | None, lambda_away_ht: float | None,
                      max_goals: int = 8) -> dict | None:
    """Half-time markets. Returns None unless first-half lambdas were
    estimated from actual half-time data (caller responsibility) —
    first-half probabilities are never fabricated from full-time data."""
    if lambda_home_ht is None or lambda_away_ht is None:
        return None
    from models.poisson import score_matrix as sm
    m = sm(lambda_home_ht, lambda_away_ht, max_goals=max_goals, renormalise=True)
    base = markets_from_matrix(m)
    return {
        "ht_home_win": base["home_win"], "ht_draw": base["draw"], "ht_away_win": base["away_win"],
        "ht_over_05": base["over"][0.5], "ht_over_15": base["over"][1.5],
        "ht_btts_yes": base["btts_yes"],
        "lambda_home_ht": lambda_home_ht, "lambda_away_ht": lambda_away_ht,
    }
