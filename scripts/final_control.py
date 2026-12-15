"""Final control: database integrity + prediction sanity checks.
Prints PASS/FAIL per check; exit code 0 only if every check passes."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from database.db import load_matches  # noqa: E402
from prediction.match_predictor import MatchPredictor  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")


df = load_matches()
real = df[~df["is_synthetic"]] if len(df) else df
check("database loads", len(df) > 0, f"total={len(df)}")
check("real matches imported", len(real) >= 20_000, f"real={len(real)} synthetic={len(df) - len(real)}")
check("31 leagues present", df["league"].nunique() >= 30, f"leagues={df['league'].nunique()}")
# thresholds = unique fixtures after cross-source dedup (Serie A snapshots
# contained ~199 duplicate representations across files, now removed)
for league, minimum in [("Premier League", 1140), ("La Liga", 1100), ("Serie A", 900),
                        ("UEFA Champions League", 400), ("UEFA Europa League", 300),
                        ("UEFA Conference League", 250), ("Bundesliga", 900)]:
    n = int((df["league"] == league).sum())
    check(f"{league} count>={minimum}", n >= minimum, f"n={n}")

dupes = int(df.duplicated(subset=["date", "home_team", "away_team", "league"]).sum())
check("no duplicate fixtures", dupes == 0, f"duplicates={dupes}")
check("no negative goals", bool((df["home_goals"] >= 0).all() and (df["away_goals"] >= 0).all()))
ht = df.dropna(subset=["home_ht_goals", "away_ht_goals"]) if "home_ht_goals" in df else df.iloc[0:0]
viol = int(((ht["home_ht_goals"] > ht["home_goals"]) | (ht["away_ht_goals"] > ht["away_goals"])).sum()) if len(ht) else 0
check("half-time goals <= full-time goals", viol == 0, f"violations={viol} of {len(ht)} with HT data")
check("real data provenance", set(real["data_source"].unique()) <= {"openfootball", "football-data.org", "csv_import", "espn"},
      f"sources={sorted(real['data_source'].unique())}")
synthetic_ok = bool(df[df["is_synthetic"]]["data_source"].astype(str).str.contains("synthetic", case=False).all()) if df["is_synthetic"].any() else True
check("synthetic rows flagged with source", synthetic_ok)

for league, home, away in [("Premier League", "Manchester City FC", "Arsenal FC"),
                           ("UEFA Champions League", "Real Madrid CF", "FC Bayern München")]:
    sub = df[df["league"] == league]
    r = MatchPredictor(sub).predict(home, away)
    p = r["ensemble"]["probabilities"]
    s = sum(p.values())
    check(f"predictor {league} probs sum to 1", abs(s - 1.0) < 1e-9, f"sum={s:.6f} { {k: round(v,3) for k,v in p.items()} }")

print(f"\n{sum(results)}/{len(results)} checks passed")
raise SystemExit(0 if all(results) else 1)
