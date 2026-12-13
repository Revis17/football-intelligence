"""Poisson model: independent Poisson scoring distributions.

Math: P(X=k) = exp(-lam) * lam^k / k!  for k >= 0, lam > 0.
Implemented with the standard library (math.lgamma) so results are
reproducible without depending on SciPy; SciPy is used where available
only as a cross-check in tests.
"""
from __future__ import annotations

import math

import numpy as np


def poisson_pmf(k: int, lam: float) -> float:
    """Probability of exactly k goals for expected goals lam."""
    if lam < 0:
        raise ValueError("lambda must be >= 0")
    if k < 0:
        return 0.0
    if lam == 0:
        return 1.0 if k == 0 else 0.0
    # log-domain for numerical stability
    log_p = -lam + k * math.log(lam) - math.lgamma(k + 1)
    return math.exp(log_p)


def poisson_distribution(lam: float, max_goals: int = 15) -> np.ndarray:
    """P(0)..P(max_goals). Does NOT renormalise: tail mass is preserved
    in `tail_probability` so truncation is never hidden."""
    return np.array([poisson_pmf(k, lam) for k in range(max_goals + 1)], dtype=float)


def tail_probability(lam: float, max_goals: int) -> float:
    """P(X > max_goals) under Poisson(lam)."""
    return float(max(0.0, 1.0 - poisson_distribution(lam, max_goals).sum()))


def score_matrix_raw(lam_home: float, lam_away: float, max_goals: int = 10) -> np.ndarray:
    """Raw (un-normalised) joint matrix P(home=i, away=j), i independent j.

    Rows = home goals, columns = away goals. Sum <= 1; the shortfall is
    the tail beyond max_goals (see `tail_probability` for each team).
    """
    ph = poisson_distribution(lam_home, max_goals)
    pa = poisson_distribution(lam_away, max_goals)
    return np.outer(ph, pa)


def score_matrix(lam_home: float, lam_away: float, max_goals: int = 10,
                 renormalise: bool = True) -> np.ndarray:
    """Score matrix, optionally renormalised to sum to 1 over the grid.

    Renormalisation is explicit: with max_goals=10 and realistic lambdas
    the discarded tail is < 0.01%, but callers must know it happened.
    """
    m = score_matrix_raw(lam_home, lam_away, max_goals)
    if renormalise:
        total = m.sum()
        if total <= 0:
            raise ValueError("score matrix has zero total probability")
        m = m / total
    return m


def expected_goals_from_history(
    matches_home: list[tuple[int, int]],
    matches_away: list[tuple[int, int]],
    league_home_avg: float,
    league_away_avg: float,
) -> tuple[float, float]:
    """Naive league-relative lambda estimator.

    matches_home: (goals_scored, goals_conceded) for the home team at home.
    matches_away: (goals_scored, goals_conceded) for the away team away.
    attack_home = scored_home / league_home_avg, etc.
    lam_home = league_home_avg * attack_home * defence_away
    where defence_away = conceded_away / league_home_avg.
    """
    if league_home_avg <= 0 or league_away_avg <= 0:
        raise ValueError("league averages must be positive")
    lam_home, lam_away = league_home_avg, league_away_avg
    if matches_home:
        scored = np.mean([g for g, _ in matches_home])
        conceded = np.mean([c for _, c in matches_home])
        lam_home = league_home_avg * (scored / league_home_avg) * (conceded / league_away_avg)
        # note: the formula above simplifies per-split; keep explicit for clarity below
        lam_home = scored * (conceded / league_away_avg)
    if matches_away:
        scored_a = np.mean([g for g, _ in matches_away])
        conceded_a = np.mean([c for _, c in matches_away])
        lam_away = scored_a * (conceded_a / league_home_avg)
    return float(np.clip(lam_home, 0.05, 5.0)), float(np.clip(lam_away, 0.05, 5.0))
