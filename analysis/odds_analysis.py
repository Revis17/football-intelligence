"""Odds / value analysis. EV is presented as a statistical expectation
per unit staked — NEVER as a guaranteed profit."""
from __future__ import annotations

ORDER = ["home", "draw", "away"]
LABELS = {"home": "Home (1)", "draw": "Draw (X)", "away": "Away (2)"}


def analyse_odds(model_probs: dict[str, float], decimal_odds: dict[str, float]) -> dict:
    """decimal_odds keys: home/draw/away (or 1/X/2)."""
    odds = {}
    keymap = {"home": "home", "1": "home", "draw": "draw", "x": "draw", "away": "away", "2": "away"}
    for k, v in (decimal_odds or {}).items():
        mapped = keymap.get(str(k).lower())
        if mapped and v and float(v) > 1.0:
            odds[mapped] = float(v)
    if len(odds) < 3:
        return {"available": False, "message": "All three decimal odds (>1.0) are required."}
    raw_implied = {k: 1.0 / odds[k] for k in ORDER}
    overround = float(sum(raw_implied.values()) - 1.0)
    total_implied = sum(raw_implied.values())
    adjusted = {k: raw_implied[k] / total_implied for k in ORDER}  # proportional margin removal
    rows = []
    for k in ORDER:
        p = float(model_probs[k])
        ev = p * odds[k] - 1.0  # expected profit per 1 unit staked, in expectation
        rows.append({
            "outcome": LABELS[k], "model_prob": p, "decimal_odds": odds[k],
            "implied_prob": raw_implied[k], "margin_adjusted_prob": adjusted[k],
            "prob_difference": p - adjusted[k], "expected_value_per_unit": ev,
            "positive_ev": bool(ev > 0),
        })
    return {
        "available": True, "overround": overround, "rows": rows,
        "limitations": ("Margin-adjusted probabilities depend on the removal method (proportional "
                        "used here). Positive EV is an expectation over many bets, not a guaranteed "
                        "profit on any single bet, and assumes odds are still obtainable."),
    }
