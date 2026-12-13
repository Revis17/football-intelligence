"""Score-matrix construction (Poisson / Dixon-Coles)."""
from __future__ import annotations

import numpy as np

from models.dixon_coles import dixon_coles_matrix
from models.poisson import score_matrix


def build_score_matrix(lambda_home: float, lambda_away: float, method: str = "dixon_coles",
                       rho: float = -0.10, max_goals: int = 10) -> np.ndarray:
    if method == "dixon_coles":
        return dixon_coles_matrix(lambda_home, lambda_away, rho=rho, max_goals=max_goals)
    if method == "poisson":
        return score_matrix(lambda_home, lambda_away, max_goals=max_goals, renormalise=True)
    raise ValueError(f"unknown score-matrix method: {method}")
