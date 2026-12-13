import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture()
def small_df():
    dates = pd.date_range("2024-08-01", periods=12, freq="7D")
    rows = []
    teams = ["Alpha", "Beta", "Gamma", "Delta"]
    rng = np.random.default_rng(7)
    i = 0
    for h in teams:
        for a in teams:
            if h == a:
                continue
            rows.append({
                "date": dates[i % len(dates)] + pd.Timedelta(days=i // len(dates)),
                "league": "Test League", "home_team": h, "away_team": a,
                "home_goals": int(rng.poisson(1.4)), "away_goals": int(rng.poisson(1.1)),
            })
            i += 1
    return pd.DataFrame(rows).convert_dtypes()


@pytest.fixture()
def larger_df():
    teams = [f"Team{i}" for i in range(8)]
    rows = []
    rng = np.random.default_rng(42)
    date = pd.Timestamp("2024-08-01")
    strength = {t: rng.uniform(0.8, 1.25) for t in teams}
    n = 0
    for _round in range(12):
        for i, h in enumerate(teams):
            a = teams[(i + 1 + _round) % len(teams)]
            if h == a:
                continue
            lam_h = 1.45 * strength[h] / strength[a]
            lam_a = 1.15 * strength[a] / strength[h]
            rows.append({
                "date": date + pd.Timedelta(days=_round * 7, hours=i),
                "league": "Synthetic Test League", "home_team": h, "away_team": a,
                "home_goals": int(rng.poisson(lam_h)), "away_goals": int(rng.poisson(lam_a)),
                "home_ht_goals": 0, "away_ht_goals": 0,
            })
            n += 1
    df = pd.DataFrame(rows)
    df["home_ht_goals"] = (df["home_goals"] * 0.4).astype(int)
    df["away_ht_goals"] = (df["away_goals"] * 0.4).astype(int)
    return df.sort_values("date").reset_index(drop=True)
