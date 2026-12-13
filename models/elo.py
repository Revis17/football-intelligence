"""Elo ratings with home advantage and goal-margin weighting.

Expected score for home: E = 1 / (1 + 10^(-(Rh + HA - Ra)/400))
Update: R += K * G(margin) * (S - E), S in {1, 0.5, 0}
G(margin) = ln(|margin|+1) style dampening (standard FiveThirtyEight form):
  margin 1 -> 1, 2 -> ~1.5, 3+ grows slowly.
"""
from __future__ import annotations

import math
import pandas as pd


class EloSystem:
    def __init__(self, initial: float = 1500.0, k: float = 20.0,
                 home_advantage: float = 65.0, margin_weighting: bool = True):
        self.initial = initial
        self.k = k
        self.home_advantage = home_advantage
        self.margin_weighting = margin_weighting
        self.ratings: dict[str, float] = {}

    def rating(self, team: str) -> float:
        return self.ratings.get(team, self.initial)

    @staticmethod
    def expected(r_home: float, r_away: float, home_advantage: float) -> float:
        return 1.0 / (1.0 + 10.0 ** (-(r_home + home_advantage - r_away) / 400.0))

    @staticmethod
    def _g(margin_abs: int) -> float:
        if margin_abs <= 1:
            return 1.0
        return 1.0 + 0.5 * math.log(margin_abs)  # 2->1.35, 3->1.55, 4->1.69

    def update(self, home: str, away: str, home_goals: int, away_goals: int) -> None:
        rh, ra = self.rating(home), self.rating(away)
        e_home = self.expected(rh, ra, self.home_advantage)
        if home_goals > away_goals:
            s_home = 1.0
        elif home_goals < away_goals:
            s_home = 0.0
        else:
            s_home = 0.5
        g = self._g(abs(home_goals - away_goals)) if self.margin_weighting else 1.0
        delta = self.k * g * (s_home - e_home)
        self.ratings[home] = rh + delta
        self.ratings[away] = ra - delta

    def fit(self, df: pd.DataFrame) -> "EloSystem":
        """Replay matches chronologically (caller must sort by date)."""
        if df is None or len(df) == 0:
            return self
        for _, r in df.iterrows():
            self.update(str(r["home_team"]), str(r["away_team"]),
                        int(r["home_goals"]), int(r["away_goals"]))
        return self

    def probabilities(self, home: str, away: str) -> dict[str, float]:
        """Convert Elo expected score to 1X2 via a draw model.

        Draw probability is estimated from rating closeness with a
        logistic decay calibrated so equal teams => ~26% draws
        (typical top-league base rate). This is an explicit modelling
        assumption, reported in `draw_assumption`.
        """
        diff = (self.rating(home) + self.home_advantage) - self.rating(away)
        e_home = self.expected(self.rating(home), self.rating(away), self.home_advantage)
        p_draw = 1.0 / (1.0 + math.exp(abs(diff) / 180.0)) * 0.52  # max 26% at diff=0
        # split remaining mass consistently with expected score
        p_home = e_home * (1.0 - p_draw)
        # expected score E = P_home + 0.5*P_draw  =>  solve consistently:
        p_home = e_home - 0.5 * p_draw
        p_away = 1.0 - p_home - p_draw
        p_home = max(p_home, 0.01); p_away = max(p_away, 0.01)
        total = p_home + p_draw + p_away
        return {"home": p_home / total, "draw": p_draw / total, "away": p_away / total,
                "draw_assumption": "logistic decay of |rating diff|, max 26% at equality"}
