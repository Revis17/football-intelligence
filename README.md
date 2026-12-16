# Football Intelligence & Probability Engine

A modular football match-probability platform: Poisson and Dixon–Coles score
models, Elo ratings, an xG model, machine-learning classifiers and a validated
ensemble — wrapped in a 9-page Streamlit dashboard with SQLite storage.

> **Important:** every output is a **statistical probability** estimated from
> the data you load. Probabilities are not guaranteed outcomes, and a positive
> expected value is a long-run expectation, never a guaranteed profit.

## Quick start

```bash
cd football-intelligence
python -m venv .venv            # optional but recommended
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python scripts/generate_sample_data.py   # (re)creates the SYNTHETIC demo dataset
python -m streamlit run app.py
```

Open the URL Streamlit prints (usually http://localhost:8501). On first run the
app auto-loads `data/raw/sample_synthetic_matches.csv` into SQLite and shows a
warning banner, because that data is **synthetic demo data only** (fictional
teams, simulated results, `is_synthetic=true` on every row).

## Hosting on the web

Free one-click Render blueprint (`render.yaml`), Docker image (`Dockerfile`),
Streamlit Community Cloud (classic UI), or a €5 VPS with automatic HTTPS via
`deploy/setup_vps.sh` — step-by-step for every path in **[HOSTING.md](HOSTING.md)**.

## Platforms: PC · Android · iOS · GitHub

One service, every device — full guide in **[PLATFORMS.md](PLATFORMS.md)**.

- **PC:** `python desktop/launcher.py` (native window/browser), or build a real
  `.exe`/`.app` with `scripts/build_desktop.ps1` / `.sh` (PyInstaller, `football_intelligence.spec`)
- **Android & iOS:** Capacitor shell in `mobile/` (+ installable PWA start page) loading
  your deployed Streamlit URL — free hosting via GitHub → Streamlit Community Cloud
- **GitHub:** local git repo included; GitHub Actions run CI on every push and build
  desktop/Android/iOS artifacts (attached to a Release when you push a `v*` tag)

## European competitions (UCL · UEL · UECL · top leagues · all European leagues)

The app ships a registry of **31 European competitions** (`data_collection/european_leagues.py`):
UEFA Champions League, Europa League and Conference League; the top-5 leagues
(Premier League, La Liga, Bundesliga, Serie A, Ligue 1); 17 further top flights
(Eredivisie, Primeira Liga, Belgium, Scotland, Turkey, Greece, Austria, Denmark,
Norway, Poland, Romania, Sweden, Switzerland, Czechia, Croatia, Serbia, Ukraine);
and 6 second tiers. The Historical Database page shows every competition with its
live match count in your database.

**Add real data for any of them (two routes — nothing is fabricated):**
1. **CSV (no key needed):** download the league's CSV in your browser from
   [football-data.co.uk](https://www.football-data.co.uk/data.php) country pages
   (free for personal prediction use; file codes like `E0`, `SP1`, `CL`), then import
   it on the app's Historical Database page — Div codes and `DD/MM/YYYY` dates are
   handled automatically and league names are normalised (e.g. `E0` → Premier League).
2. **API (13 competitions):** set `FOOTBALL_DATA_API_KEY` in `.env`
   (free key: football-data.org), then on the Settings page pick e.g.
   *UEFA Champions League* and fetch — matches are stored and appear in all dropdowns.

Imported leagues work everywhere instantly: predictor, team/league analysis,
correct-score and goals pages, and backtests. (Desktop/Android builds use your
local database, so import on the device you run — the shipped demo data stays synthetic.)

**Real data already imported locally:** `python scripts/import_openfootball.py`
pulls public-domain results from the [openfootball](https://github.com/openfootball)
GitHub repos (UCL/UEL/UECL + 26 more leagues, 2023-24 → 2025-26 where files exist;
2025-26 is partial for some leagues in the source). This added **~21,900 real
matches across 31 leagues** to the local database (the DB itself stays out of git).
Re-running the script is safe (duplicates are skipped).

## Premium web app (recommended UI)

A hand-built premium frontend (custom logo, dark glass dashboard — no Streamlit look)
served by a small FastAPI backend that reuses the same prediction engine:

```bash
python api_server.py          # http://127.0.0.1:8600
python desktop/launcher.py --premium   # same, via the desktop launcher
```

Pages: Dashboard · Match Predictor (animated probability bars) · Team Analysis ·
League Analysis · Correct Score heatmap · Goals Probability · Model Performance
(backtest) · Data & Leagues. Logo: `static/logo.svg` (shield + ball + probability
bars; PNG renders in `static/` and `mobile/www/icons/`, regenerate with
`python scripts/generate_logo.py`). The Streamlit app (`python -m streamlit run app.py`)
remains fully available as the classic/admin interface.

## Pages

| Page | What it does |
|---|---|
| Dashboard | League table, headline aggregates, team goals-trend chart |
| Match Predictor | 1X2 ensemble probabilities, λ + confidence intervals, factors, reliability, optional odds EV, manual λ override, optional ML |
| Team Analysis | Last-5/10 form, home/away splits, GF/GA averages, Elo, xG if present, rest days, congestion, head-to-head |
| League Analysis | Outcome percentages, scoring averages, table, recent matches, xG missing rate |
| Correct Score Explorer | Score heatmap (0–8), buckets incl. “other”, ranked top scores |
| Goals Probability | Over/Under 0.5–4.5, BTTS, total-goals distribution, half-time goals if HT data exists |
| Model Performance | Chronological backtests (expanding-window score models + ML), accuracy/log-loss/Brier/RPS, confusion matrix, calibration |
| Historical Database | CSV import, manual entry (Pydantic-validated), load synthetic demo, DB backup, duplicate-safe storage |
| Settings | ρ, half-life, xG toggle, matrix size, disable models, API status |

## Models (and the maths)

- **Poisson** (`models/poisson.py`) — `P(k)=e^{-λ}λ^k/k!`, computed in the log
  domain. Score matrix is the outer product; truncation beyond the grid is
  reported as tail probability, never silently renormalised away (the
  renormalised variant is explicit).
- **Dixon–Coles** (`models/dixon_coles.py`) — τ-correction for the low-score
  cells (0-0, 0-1, 1-0, 1-1) with parameter ρ (default −0.10, shown in the UI).
- **Attack/defence strengths** (`models/strength.py`) — time-weighted
  (half-life configurable), league-relative λ from home/away splits. Teams with
  no history fall back to league averages and are flagged via prior-match counts.
- **Elo** (`models/elo.py`) — home advantage (65 pts), K=20, goal-margin
  dampening; converted to 1X2 with an explicit draw model (max 26% at equality).
- **xG model** (`models/xg_model.py`) — uses xG/xGA **only if coverage ≥ 50%**;
  otherwise falls back to goals and says so. xG is never fabricated.
- **ML** (`models/machine_learning.py`) — leakage-free expanding features
  (Elo diff, λ log-ratio, attack/defence ratios, form, rest diff…). Logistic
  regression, random forest, histogram gradient boosting; XGBoost/LightGBM if
  installed (optional dependencies, detected automatically).
- **Ensemble** (`models/ensemble.py`) — weights ∝ 1/(out-of-sample log loss)
  when validation scores exist, otherwise equal weights (labelled as such).
  Models can be disabled in Settings.

Half-time markets are computed **only** when the loaded data contains real
half-time goals; otherwise the UI says they are unavailable.

## Data format

CSV needs at least: `date, home_team, away_team, home_goals, away_goals`.
Common aliases are accepted (`FTHG/FTAG`, `HG/AG`, …). Optional columns
(`home_ht_goals`, `home_xg`, `home_xga`, shots, possession, corners, cards…)
stay **missing** when absent — nothing is invented. Provenance columns
`is_synthetic` and `data_source` distinguish demo/manual/API data.

External API: copy `.env.example` → `.env`, set `FOOTBALL_DATA_API_KEY`
(football-data.org v4). Without a key the client returns no data with a clear
warning. Keys are read from the environment only — never hard-coded.

## Database

SQLite (`data/database/football.db`) with tables for leagues, teams, matches
(unique on date+home+away+league → duplicates are ignored), team stats,
predictions, model evaluations, API sources and model versions. Schema is
created safely on startup (`CREATE TABLE IF NOT EXISTS`); backups are one click
on the Historical Database page.

## Testing

```bash
python -m pytest tests -q
python scripts/smoke_test_ui.py   # headless check of all 9 pages + a live prediction
```

The suite (35 tests) independently validates Poisson PMFs against SciPy and
closed-form values, Dixon–Coles τ cells, 1X2/BTTS/Over-Under identities,
matrix sums, the analytic BTTS/product formulas, Elo/ensemble maths, ML
leakage-freedom, chronological backtesting, odds EV, CSV aliases, Pydantic
validation and SQLite duplicate protection.

## Project layout

```
app.py                  Streamlit entry point (9 pages via sidebar)
models/                 poisson, dixon_coles, strength, elo, xg_model, machine_learning, ensemble
prediction/             match_predictor, score_matrix, probability_engine, goals_analysis, uncertainty
data_collection/        csv_importer, api_client, data_validation (Pydantic), preprocessing
analysis/               team_analysis, league_analysis, form_analysis, odds_analysis
evaluation/             backtesting, metrics, calibration
database/               schema, db (SQLite)
dashboard/              charts (Plotly), components, pages/*
data/raw/sample_synthetic_matches.csv   SYNTHETIC demo data (132 fictional matches)
tests/                  pytest suite
scripts/                generate_sample_data.py, smoke_test_ui.py
```

## Limitations (read before trusting any number)

- λ estimates from thin splits (few prior venue matches) are imprecise — the
  reliability badge (High/Moderate/Low) is computed from actual prior counts,
  data completeness, model agreement and validation loss; it describes *data
  reliability*, not the chance an outcome occurs.
- The simple attack/defence estimator is a transparent baseline, not a fitted
  Dixon–Coles maximum-likelihood model; ρ is a parameter you set, not estimated.
- ML needs enough history (≥ ~40 feature rows incl. all classes) and its
  backtest uses a chronological 80/20 split — small samples will be noisy.
- Odds EV assumes the quoted odds are obtainable; margin removal here is the
  proportional method.
- The demo dataset is synthetic and must never be quoted as real football data.

Python 3.11+ (developed and verified on 3.14).
