"""Goals-market helpers: totals distribution and clean-sheet/SF probabilities."""
from __future__ import annotations

import numpy as np

from models.poisson import poisson_pmf


def total_goals_distribution(matrix: np.ndarray) -> dict[int, float]:
    m = np.asarray(matrix, dtype=float)
    n = m.shape[0]
    dist: dict[int, float] = {}
    for i in range(n):
        for j in range(n):
            if m[i, j] > 0:
                dist[i + j] = dist.get(i + j, 0.0) + float(m[i, j])
    return dict(sorted(dist.items()))


def analytic_total_distribution(lambda_home: float, lambda_away: float, max_goals: int = 15) -> dict[int, float]:
    """Sum of two independent Poissons is Poisson(lam_h+lam_a) — cross-check
    against the matrix-derived distribution."""
    lam = lambda_home + lambda_away
    return {k: poisson_pmf(k, lam) for k in range(max_goals + 1)}
