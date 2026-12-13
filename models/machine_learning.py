"""Machine-learning 1X2 models with leakage-free expanding features.

Every feature for match i is computed ONLY from matches before i.
Training/test evaluation uses a chronological split. XGBoost/LightGBM
are used only if installed (they are optional dependencies).
"""
from __future__ import annotations

import math
from collections import defaultdict, deque

import numpy as np
import pandas as pd

from models.elo import EloSystem

LABELS = ["home", "draw", "away"]  # y codes 0,1,2
FEATURE_NAMES = [
    "elo_diff_adj", "lambda_log_diff", "home_attack_ratio", "home_defence_ratio",
    "away_attack_ratio", "away_defence_ratio", "form5_points_diff",
    "scored_avg_diff_10", "rest_days_diff", "n_home_prior", "n_away_prior",
]


def _outcome(hg: int, ag: int) -> int:
    return 0 if hg > ag else (2 if ag > hg else 1)


def build_features(df: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray, pd.Series]:
    """Expanding-window features. Returns (X, y, dates) aligned, dropping
    rows where either team has <3 prior matches (insufficient history)."""
    if df is None or len(df) == 0:
        return pd.DataFrame(columns=FEATURE_NAMES), np.array([], dtype=int), pd.Series(dtype="datetime64[ns]")
    d = df.sort_values("date").reset_index(drop=True)
    elo = EloSystem()
    hist: dict[str, list[tuple[int, int]]] = defaultdict(list)   # (scored, conceded)
    last_date: dict[str, pd.Timestamp] = {}
    last5_pts: dict[str, deque] = defaultdict(lambda: deque(maxlen=5))
    league_h_sum = league_a_sum = 0.0
    league_n = 0
    rows, ys, dates = [], [], []
    for _, r in d.iterrows():
        home, away = str(r["home_team"]), str(r["away_team"])
        hg, ag = int(r["home_goals"]), int(r["away_goals"])
        date = pd.to_datetime(r["date"])
        lh = league_h_sum / league_n if league_n else 1.35
        la = league_a_sum / league_n if league_n else 1.10
        lh, la = max(lh, 0.2), max(la, 0.2)
        hh, ha = hist[home], hist[away]
        if len(hh) >= 3 and len(ha) >= 3:
            def avg(lst, idx):
                return float(np.mean([t[idx] for t in lst]))
            home_attack = avg(hh, 0) / lh
            home_def = avg(hh, 1) / la
            away_attack = avg(ha, 0) / la
            away_def = avg(ha, 1) / lh
            lam_h = np.clip(avg(hh, 0) * (avg(ha, 1) / lh), 0.05, 5.0)
            lam_a = np.clip(avg(ha, 0) * (avg(hh, 1) / la), 0.05, 5.0)
            rest_h = (date - last_date[home]).days if home in last_date else 7
            rest_a = (date - last_date[away]).days if away in last_date else 7
            rows.append([
                elo.rating(home) + elo.home_advantage - elo.rating(away),
                math.log(lam_h) - math.log(lam_a),
                home_attack, home_def, away_attack, away_def,
                sum(last5_pts[home]) - sum(last5_pts[away]),
                avg(hh[-10:], 0) - avg(ha[-10:], 0),
                rest_h - rest_a, len(hh), len(ha),
            ])
            ys.append(_outcome(hg, ag)); dates.append(date)
        # update state AFTER feature extraction (no leakage)
        elo.update(home, away, hg, ag)
        hist[home].append((hg, ag)); hist[away].append((ag, hg))
        last_date[home] = date; last_date[away] = date
        last5_pts[home].append(3 if hg > ag else (1 if hg == ag else 0))
        last5_pts[away].append(3 if ag > hg else (1 if ag == hg else 0))
        league_h_sum += hg; league_a_sum += ag; league_n += 1
    X = pd.DataFrame(rows, columns=FEATURE_NAMES)
    return X, np.array(ys, dtype=int), pd.Series(pd.to_datetime(dates))


def features_for_fixture(df: pd.DataFrame, home_team: str, away_team: str,
                         fixture_date=None) -> np.ndarray | None:
    """Feature vector for a future fixture from all history in df."""
    X, y, _ = build_features(df)
    # recompute final-state features directly from full history:
    if df is None or len(df) == 0:
        return None
    d = df.sort_values("date")
    elo = EloSystem().fit(d)
    lh = float(d["home_goals"].mean()) or 1.35
    la = float(d["away_goals"].mean()) or 1.10

    def team_hist(team):
        scored, conceded = [], []
        for _, r in d.iterrows():
            if r["home_team"] == team:
                scored.append(int(r["home_goals"])); conceded.append(int(r["away_goals"]))
            elif r["away_team"] == team:
                scored.append(int(r["away_goals"])); conceded.append(int(r["home_goals"]))
        return scored, conceded

    def pts5(team):
        pts = []
        for _, r in list(d.iterrows())[::-1]:
            if r["home_team"] == team:
                pts.append(3 if r["home_goals"] > r["away_goals"] else (1 if r["home_goals"] == r["away_goals"] else 0))
            elif r["away_team"] == team:
                pts.append(3 if r["away_goals"] > r["home_goals"] else (1 if r["away_goals"] == r["home_goals"] else 0))
            if len(pts) == 5:
                break
        return sum(pts)

    hs, hc = team_hist(home_team); as_, ac = team_hist(away_team)
    if len(hs) < 3 or len(as_) < 3:
        return None
    lam_h = np.clip(np.mean(hs) * (np.mean(ac) / max(lh, 0.2)), 0.05, 5.0)
    lam_a = np.clip(np.mean(as_) * (np.mean(hc) / max(la, 0.2)), 0.05, 5.0)
    rest_diff = 0
    if fixture_date is not None:
        fd = pd.to_datetime(fixture_date)
        lh_date = d[d["home_team"] == home_team]["date"].max()
        la_date = d[d["away_team"] == away_team]["date"].max()
        if pd.notna(lh_date) and pd.notna(la_date):
            rest_diff = (fd - pd.to_datetime(lh_date)).days - (fd - pd.to_datetime(la_date)).days
    return np.array([[
        elo.rating(home_team) + elo.home_advantage - elo.rating(away_team),
        math.log(lam_h) - math.log(lam_a),
        np.mean(hs) / max(lh, 0.2), np.mean(hc) / max(la, 0.2),
        np.mean(as_) / max(la, 0.2), np.mean(ac) / max(lh, 0.2),
        pts5(home_team) - pts5(away_team),
        np.mean(hs[-10:]) - np.mean(as_[-10:]),
        rest_diff, len(hs), len(as_),
    ]], dtype=float)


def make_model(name: str):
    name = name.lower()
    if name == "logistic_regression":
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
        return make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    if name == "random_forest":
        from sklearn.ensemble import RandomForestClassifier
        return RandomForestClassifier(n_estimators=300, min_samples_leaf=5, random_state=42, n_jobs=-1)
    if name == "gradient_boosting":
        from sklearn.ensemble import HistGradientBoostingClassifier
        return HistGradientBoostingClassifier(random_state=42, max_iter=200, learning_rate=0.06)
    if name == "xgboost":
        from xgboost import XGBClassifier
        return XGBClassifier(n_estimators=300, max_depth=3, learning_rate=0.05,
                             subsample=0.9, colsample_bytree=0.9, random_state=42,
                             eval_metric="mlogloss", n_jobs=-1)
    if name == "lightgbm":
        from lightgbm import LGBMClassifier
        return LGBMClassifier(n_estimators=300, learning_rate=0.05, random_state=42, verbose=-1, n_jobs=-1)
    raise ValueError(f"unknown model {name}")


def available_ml_models() -> list[str]:
    models = ["logistic_regression", "random_forest", "gradient_boosting"]
    try:
        import xgboost  # noqa: F401
        models.append("xgboost")
    except ImportError:
        pass
    try:
        import lightgbm  # noqa: F401
        models.append("lightgbm")
    except ImportError:
        pass
    return models
