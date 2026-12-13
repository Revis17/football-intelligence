"""Dixon-Coles (1997) low-score dependence correction.

tau(x, y, rho, lam, mu):
  (0,0): 1 - lam*mu*rho
  (0,1): 1 + lam*rho
  (1,0): 1 + mu*rho
  (1,1): 1 - rho
  else:  1
The corrected joint probability is P_pois(x;lam)*P_pois(y;mu)*tau,
renormalised over the grid. rho is typically small and negative
(~ -0.1); it is a fitted/assumed parameter and is always reported,
never hidden.
"""
from __future__ import annotations

import numpy as np

from models.poisson import score_matrix_raw


def tau(x: int, y: int, lam: float, mu: float, rho: float) -> float:
    if x == 0 and y == 0:
        return 1.0 - lam * mu * rho
    if x == 0 and y == 1:
        return 1.0 + lam * rho
    if x == 1 and y == 0:
        return 1.0 + mu * rho
    if x == 1 and y == 1:
        return 1.0 - rho
    return 1.0


def dixon_coles_matrix(lam_home: float, lam_away: float, rho: float = -0.10,
                       max_goals: int = 10) -> np.ndarray:
    """Renormalised Dixon-Coles score matrix (rows=home, cols=away)."""
    base = score_matrix_raw(lam_home, lam_away, max_goals)
    adj = np.array([[tau(i, j, lam_home, lam_away, rho) for j in range(max_goals + 1)]
                    for i in range(max_goals + 1)])
    adj = np.clip(adj, 0.0, None)  # tau must never produce negative probability
    m = base * adj
    total = m.sum()
    if total <= 0:
        raise ValueError("Dixon-Coles matrix has zero total probability")
    return m / total
