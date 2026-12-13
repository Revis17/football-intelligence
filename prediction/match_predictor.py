"""Match predictor: orchestrates lambda estimation -> score matrix ->
markets -> Elo/ML ensemble -> uncertainty, in one transparent object."""
from __future__ import annotations

from datetime import datetime

import pandas as pd

from models.dixon_coles import dixon_coles_matrix
from models.elo import EloSystem
from models.poisson import score_matrix as poisson_matrix
from models.strength import estimate_lambdas
from models.xg_model import estimate_lambdas_xg, xg_coverage
from prediction.probability_engine import half_time_markets, markets_from_matrix
from prediction.uncertainty import (classify_reliability, entropy, explain_factors,
                                    lambda_confidence_interval)
from models import ensemble as ens


class MatchPredictor:
    def __init__(self, df: pd.DataFrame | None = None, rho: float = -0.10,
                 half_life_days: float = 365.0, use_xg: bool = True,
                 max_goals: int = 10, disabled_models: set[str] | None = None):
        self.df = df if df is not None else pd.DataFrame(
            columns=["date", "league", "home_team", "away_team", "home_goals", "away_goals"])
        if len(self.df):
            self.df = self.df.sort_values("date").reset_index(drop=True)
        self.rho = rho
        self.half_life_days = half_life_days
        self.use_xg = use_xg
        self.max_goals = max_goals
        self.disabled_models = disabled_models or set()
        self.elo = EloSystem().fit(self.df) if len(self.df) else EloSystem()
        self._ml_model = None
        self._ml_logloss = None

    # -- optional ML ------------------------------------------------------
    def train_ml(self, model_name: str = "random_forest", validation: dict | None = None):
        """Train ML on full history (for prediction). `validation` may carry
        an out-of-sample log loss used for ensemble weights."""
        from models.machine_learning import build_features, make_model
        X, y, _ = build_features(self.df)
        if len(X) < 30 or len(set(y)) < 3:
            self._ml_model = None
            return None
        model = make_model(model_name)
        model.fit(X, y)
        self._ml_model = (model_name, model)
        if validation and model_name in validation:
            self._ml_logloss = validation[model_name]
        return model

    # -- main prediction --------------------------------------------------
    def predict(self, home_team: str, away_team: str, fixture_date=None,
                manual_lambda_home: float | None = None,
                manual_lambda_away: float | None = None,
                odds: dict | None = None) -> dict:
        if self.use_xg:
            est = estimate_lambdas_xg(self.df, home_team, away_team,
                                      reference=fixture_date, half_life_days=self.half_life_days)
        else:
            est = estimate_lambdas(self.df, home_team, away_team,
                                   reference=fixture_date, half_life_days=self.half_life_days)
        lam_h = float(manual_lambda_home) if manual_lambda_home is not None else est["lambda_home"]
        lam_a = float(manual_lambda_away) if manual_lambda_away is not None else est["lambda_away"]

        matrix_dc = dixon_coles_matrix(lam_h, lam_a, rho=self.rho, max_goals=self.max_goals)
        matrix_pois = poisson_matrix(lam_h, lam_a, max_goals=self.max_goals, renormalise=True)
        matrix = matrix_dc if "dixon_coles" not in self.disabled_models else matrix_pois
        markets = markets_from_matrix(matrix)
        markets["expected_goals_home"] = lam_h
        markets["expected_goals_away"] = lam_a
        markets["total_expected_goals"] = lam_h + lam_a

        probs_by_model = {
            "dixon_coles": {"home": markets["home_win"], "draw": markets["draw"], "away": markets["away_win"]}
            if "dixon_coles" not in self.disabled_models else None,
            "elo": self.elo.probabilities(home_team, away_team) if "elo" not in self.disabled_models else None,
        }
        probs_by_model = {k: {l: v[l] for l in ("home", "draw", "away")} for k, v in probs_by_model.items() if v}

        if self._ml_model and "machine_learning" not in self.disabled_models:
            try:
                from models.machine_learning import FEATURE_NAMES, features_for_fixture
                name, model = self._ml_model
                vec = features_for_fixture(self.df, home_team, away_team, fixture_date)
                if vec is not None:
                    vec_df = pd.DataFrame(vec, columns=FEATURE_NAMES)
                    raw = model.predict_proba(vec_df)[0]
                    # map model classes_ to LABELS order
                    ordered = {lab: 0.0 for lab in ("home", "draw", "away")}
                    label_map = {0: "home", 1: "draw", 2: "away"}
                    for cls, p in zip(model.classes_, raw):
                        ordered[label_map[int(cls)]] = float(p)
                    s = sum(ordered.values())
                    if s > 0:
                        probs_by_model["machine_learning"] = {k: v / s for k, v in ordered.items()}
            except Exception as exc:  # ML is optional; never crash the predictor
                probs_by_model.pop("machine_learning", None)
                ml_note = f"ML prediction unavailable: {exc}"
            else:
                ml_note = None
        else:
            ml_note = "ML model not trained / insufficient history."

        loglosses = {}
        if self._ml_logloss is not None:
            loglosses["machine_learning"] = self._ml_logloss
        weights = ens.compute_weights(loglosses, self.disabled_models) if loglosses else None
        combined = ens.combine(probs_by_model, weights=weights, disabled=self.disabled_models)

        # half-time only from actual HT data
        ht = None
        if len(self.df) and {"home_ht_goals", "away_ht_goals"} <= set(self.df.columns):
            sub = self.df.dropna(subset=["home_ht_goals", "away_ht_goals"])
            # HT ratio estimated from real HT columns, per team scoring share
            if len(sub) >= 20:
                ht_home_for = sub[sub["home_team"] == home_team]["home_ht_goals"]
                ht_away_for = sub[sub["away_team"] == away_team]["away_ht_goals"]
                if len(ht_home_for) >= 3 and len(ht_away_for) >= 3:
                    r_h = float(ht_home_for.mean()) / max(float(ht_home_for.mean()) + 1e-9, 1e-9)
                    # scale full-time lambda by observed HT/FT ratio for that team
                    ft_h = sub[sub["home_team"] == home_team]["home_goals"].mean()
                    ft_a = sub[sub["away_team"] == away_team]["away_goals"].mean()
                    ratio_h = (ht_home_for.mean() / ft_h) if ft_h and ft_h > 0 else 0.45
                    ratio_a = (ht_away_for.mean() / ft_a) if ft_a and ft_a > 0 else 0.45
                    ht = half_time_markets(lam_h * float(ratio_h), lam_a * float(ratio_a))
                    if ht:
                        ht["basis"] = "estimated from observed half-time goals in data"

        xg = xg_coverage(self.df)
        completeness = 0.0
        if len(self.df):
            required = ["home_goals", "away_goals"]
            completeness = float(self.df[required].notna().all(axis=1).mean())
        reliability = classify_reliability(
            est["n_home"], est["n_away"], xg_coverage=xg["coverage"],
            model_agreement=combined["model_agreement"],
            validation_logloss=self._ml_logloss, completeness=completeness)
        elo_diff = (self.elo.rating(home_team) + self.elo.home_advantage) - self.elo.rating(away_team)

        result = {
            "home_team": home_team, "away_team": away_team, "fixture_date": fixture_date,
            "lambda_home": lam_h, "lambda_away": lam_a,
            "lambda_home_ci": lambda_confidence_interval(lam_h, max(est["n_home"], 1)),
            "lambda_away_ci": lambda_confidence_interval(lam_a, max(est["n_away"], 1)),
            "league_home_avg": est["league_home_avg"], "league_away_avg": est["league_away_avg"],
            "lambda_source": est.get("source", "goals"),
            "xg_coverage": xg,
            "n_home_prior": est["n_home"], "n_away_prior": est["n_away"],
            "score_matrix": matrix, "markets": markets,
            "poisson_markets": markets_from_matrix(matrix_pois),
            "ensemble": combined,
            "elo_diff_adj": float(elo_diff),
            "elo_home": self.elo.rating(home_team), "elo_away": self.elo.rating(away_team),
            "reliability": reliability,
            "uncertainty_entropy": entropy([combined["probabilities"][l] for l in ("home", "draw", "away")]),
            "factors": explain_factors(lam_h, lam_a, est["league_home_avg"], est["league_away_avg"], float(elo_diff)),
            "half_time": ht,
            "ml_note": ml_note,
            "rho": self.rho,
            "disclaimer": "Probabilities are statistical estimates, not guaranteed outcomes.",
        }
        if odds:
            from analysis.odds_analysis import analyse_odds
            result["odds_analysis"] = analyse_odds(combined["probabilities"], odds)
        return result
