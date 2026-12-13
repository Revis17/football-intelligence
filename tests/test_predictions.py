import numpy as np
import pandas as pd
import pytest

from models.elo import EloSystem
from models.ensemble import combine, compute_weights
from prediction.match_predictor import MatchPredictor


def test_elo_probabilities_sum_to_one():
    elo = EloSystem()
    elo.update("A", "B", 3, 0)
    probs = elo.probabilities("A", "B")
    assert probs["home"] + probs["draw"] + probs["away"] == pytest.approx(1.0)
    assert probs["home"] > probs["away"]


def test_elo_no_update_on_unplayed():
    elo = EloSystem()
    assert elo.rating("New") == 1500.0


def test_predictor_end_to_end(larger_df):
    pred = MatchPredictor(larger_df)
    result = pred.predict("Team0", "Team1")
    probs = result["ensemble"]["probabilities"]
    assert sum(probs.values()) == pytest.approx(1.0)
    assert result["lambda_home"] > 0 and result["lambda_away"] > 0
    assert result["markets"]["home_win"] + result["markets"]["draw"] + result["markets"]["away_win"] == pytest.approx(1.0)
    assert result["reliability"]["level"] in (
        "High data reliability", "Moderate data reliability", "Low data reliability")
    assert result["half_time"] is not None  # larger_df has HT columns


def test_predictor_empty_history_is_low_reliability():
    pred = MatchPredictor(pd.DataFrame(
        columns=["date", "league", "home_team", "away_team", "home_goals", "away_goals"]))
    result = pred.predict("X", "Y")
    assert result["reliability"]["level"] == "Low data reliability"
    assert result["half_time"] is None


def test_predictor_manual_lambdas():
    pred = MatchPredictor(pd.DataFrame(
        columns=["date", "league", "home_team", "away_team", "home_goals", "away_goals"]))
    result = pred.predict("X", "Y", manual_lambda_home=2.5, manual_lambda_away=0.5)
    assert result["lambda_home"] == 2.5
    assert result["markets"]["home_win"] > 0.6


def test_disable_model():
    from prediction.match_predictor import MatchPredictor as MP
    df = pd.DataFrame(columns=["date", "league", "home_team", "away_team", "home_goals", "away_goals"])
    result = MP(df, disabled_models={"elo"}).predict("X", "Y")
    assert "elo" not in result["ensemble"]["active_models"]


def test_ensemble_weights_from_logloss():
    w = compute_weights({"a": 1.0, "b": 2.0})
    assert w["a"] == pytest.approx(2 / 3)
    assert w["b"] == pytest.approx(1 / 3)


def test_ensemble_combination_sums():
    out = combine({"m1": {"home": 0.6, "draw": 0.25, "away": 0.15},
                   "m2": {"home": 0.4, "draw": 0.3, "away": 0.3}})
    assert sum(out["probabilities"].values()) == pytest.approx(1.0)
    assert out["probabilities"]["home"] == pytest.approx(0.5)


def test_ml_features_leakage_free_and_trainable(larger_df):
    from models.machine_learning import build_features, make_model
    X, y, dates = build_features(larger_df)
    assert len(X) < len(larger_df)  # early rows dropped for insufficient history
    assert len(X) == len(y)
    assert dates.is_monotonic_increasing
    if len(set(y)) == 3 and len(X) >= 30:
        split = int(len(X) * 0.8)
        model = make_model("logistic_regression")
        model.fit(X.iloc[:split], y[:split])
        probs = model.predict_proba(X.iloc[split:])
        assert probs.shape[0] == len(y) - split


def test_backtest_chronological(larger_df):
    from evaluation.backtesting import backtest_score_model
    res = backtest_score_model(larger_df, method="poisson", min_train=20)
    assert res["n"] > 0
    assert 0.0 <= res["accuracy"] <= 1.0
    assert res["log_loss"] > 0


def test_odds_analysis():
    from analysis.odds_analysis import analyse_odds
    out = analyse_odds({"home": 0.6, "draw": 0.25, "away": 0.15},
                       {"home": 2.0, "draw": 4.0, "away": 4.0})
    assert out["available"]
    assert out["overround"] == pytest.approx(0.5 + 0.25 + 0.25 - 1.0)
    home_row = [r for r in out["rows"] if "Home" in r["outcome"]][0]
    assert home_row["expected_value_per_unit"] == pytest.approx(0.6 * 2.0 - 1.0)
    assert "not a guaranteed" in out["limitations"]


def test_missing_xg_never_fabricated(larger_df):
    from models.xg_model import xg_coverage
    cov = xg_coverage(larger_df)
    assert cov["available"] is False  # larger_df has no xG columns
