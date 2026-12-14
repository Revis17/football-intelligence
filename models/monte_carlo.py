"""Monte Carlo match simulation (independent Poisson, seeded).

Draws `n` scorelines from Poisson(lambda_home) x Poisson(lambda_away)
with numpy's Generator(PCG64(seed)) — fully reproducible for a given seed.
Frequencies are simulation estimates; with large n they converge to the
analytic Poisson probabilities (tested against them).
"""
from __future__ import annotations

from collections import Counter

import numpy as np


def simulate(lambda_home: float, lambda_away: float, n: int = 100_000,
             seed: int = 42) -> dict:
    if lambda_home < 0 or lambda_away < 0:
        raise ValueError("lambdas must be >= 0")
    if not (100 <= n <= 1_000_000):
        raise ValueError("n must be between 100 and 1,000,000")
    rng = np.random.default_rng(seed)
    home_goals = rng.poisson(lambda_home, size=n)
    away_goals = rng.poisson(lambda_away, size=n)

    p_home = float(np.mean(home_goals > away_goals))
    p_draw = float(np.mean(home_goals == away_goals))
    p_away = float(np.mean(away_goals > home_goals))
    total = home_goals + away_goals
    totals_dist = {int(k): float(v) for k, v in Counter(total.tolist()).items()}
    totals_dist = {k: totals_dist[k] / n for k in sorted(totals_dist)}
    scorelines = Counter(zip(home_goals.tolist(), away_goals.tolist()))
    top = [(int(h), int(a), c / n) for (h, a), c in scorelines.most_common(10)]
    return {
        "n": int(n), "seed": int(seed),
        "lambda_home": float(lambda_home), "lambda_away": float(lambda_away),
        "probs": {"home": p_home, "draw": p_draw, "away": p_away},
        "btts_yes": float(np.mean((home_goals >= 1) & (away_goals >= 1))),
        "over_25": float(np.mean(total > 2.5)), "under_25": float(np.mean(total <= 2.5)),
        "over_35": float(np.mean(total > 3.5)), "under_15": float(np.mean(total <= 1.5)),
        "total_goals_distribution": totals_dist,
        "top_scorelines": [[h, a, p] for h, a, p in top],
        "total_goals_quantiles": {
            "p10": int(np.quantile(total, 0.10)), "median": int(np.quantile(total, 0.50)),
            "p90": int(np.quantile(total, 0.90)),
        },
        "method": "Independent Poisson Monte Carlo (seeded); frequencies converge to analytic Poisson probabilities.",
    }
