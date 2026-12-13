"""Generate the SYNTHETIC demo dataset (clearly flagged in every row).

Teams are fictional, results are simulated from known Poisson lambdas
with a fixed seed for reproducibility. This data exists only to
demonstrate the workflow — it is NOT real football data.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "sample_synthetic_matches.csv"

TEAMS = {
    # fictional clubs: (attack strength, defence weakness multiplier)
    "Harbor City": (1.25, 0.85), "North United": (1.10, 0.95), "Royal Athletic": (1.05, 1.00),
    "Eastvale Rovers": (0.95, 1.05), "Kingsport FC": (1.15, 0.90), "Milltown Wanderers": (0.85, 1.15),
    "Southgate Town": (0.90, 1.10), "Westfield City": (1.20, 0.88), "Cedarbridge": (0.80, 1.20),
    "Ironhaven": (1.00, 1.00), "Brookside": (0.88, 1.08), "Valley Forge FC": (1.08, 0.98),
}
LEAGUE_HOME, LEAGUE_AWAY = 1.45, 1.15


def round_robin(names):
    """Double round-robin via circle method: 22 weekly rounds, 132 matches."""
    rounds = []
    for leg in range(2):
        rotating = names[:]
        for _ in range(len(names) - 1):
            fixtures = []
            for i in range(len(names) // 2):
                a, b = rotating[i], rotating[-1 - i]
                fixtures.append((a, b) if leg == 0 else (b, a))
            rounds.append(fixtures)
            rotating = [rotating[0], rotating[-1]] + rotating[1:-1]
    return rounds


def main():
    rng = np.random.default_rng(42)
    rows = []
    date = pd.Timestamp("2024-08-10")
    for fixtures in round_robin(list(TEAMS)):
        for home, away in fixtures:
            ha, hd = TEAMS[home]
            aa, ad = TEAMS[away]
            lam_h = max(0.15, LEAGUE_HOME * ha * ad)
            lam_a = max(0.15, LEAGUE_AWAY * aa * hd)
            hg = int(rng.poisson(lam_h))
            ag = int(rng.poisson(lam_a))
            rows.append({
                "date": date.strftime("%Y-%m-%d"), "league": "Synthetic Demo League",
                "home_team": home, "away_team": away, "home_goals": hg, "away_goals": ag,
                "home_ht_goals": int(rng.binomial(hg, 0.45)) if hg else 0,
                "away_ht_goals": int(rng.binomial(ag, 0.45)) if ag else 0,
                # synthetic xG: noisy proxy around lambda (demo only, flagged synthetic)
                "home_xg": round(float(max(0.05, rng.normal(lam_h, 0.35))), 2),
                "away_xg": round(float(max(0.05, rng.normal(lam_a, 0.35))), 2),
                "home_xga": round(float(max(0.05, rng.normal(lam_a, 0.35))), 2),
                "away_xga": round(float(max(0.05, rng.normal(lam_h, 0.35))), 2),
                "home_shots": int(rng.poisson(11)), "away_shots": int(rng.poisson(9)),
                "is_synthetic": "true", "data_source": "synthetic_demo_generator",
            })
        date += pd.Timedelta(days=7)
    df = pd.DataFrame(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT, index=False)
    print(f"Wrote {len(df)} synthetic matches to {OUT}")
    print(df.head(3).to_string(index=False))


if __name__ == "__main__":
    main()
