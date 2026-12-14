"""Deterministic match-briefing narrator.

Turns computed model inputs (form, momentum, head-to-head, rest, scoring
expectation, reliability) into a short commentator-style briefing.
Every sentence is derived from supplied numbers only — no invented facts.
"""
from __future__ import annotations


def generate_briefing(home: str, away: str, *, form_home: dict, form_away: dict,
                      momentum_home: dict | None, momentum_away: dict | None,
                      h2h: dict | None, probs: dict, lambda_home: float, lambda_away: float,
                      over_25: float, btts_yes: float, top_score: tuple | None,
                      reliability_level: str = "", rest_home=None, rest_away=None) -> list[str]:
    out: list[str] = []
    # 1) scoring expectation / favourite
    fav = home if probs.get("home", 0) >= probs.get("away", 0) else away
    edge = abs(lambda_home - lambda_away)
    if edge >= 0.5:
        out.append(f"{fav} carry the scoring edge — expected goals {lambda_home:.2f} to {lambda_away:.2f} "
                   f"in favour of {'the hosts' if fav == home else 'the visitors'}.")
    else:
        out.append(f"The model sees a closely matched contest (expected goals {lambda_home:.2f}–{lambda_away:.2f}); "
                   f"the draw is very much alive at {probs.get('draw', 0):.0%}.")
    # 2) form
    fh, fa = form_home.get("form", ""), form_away.get("form", "")
    if fh or fa:
        out.append(f"Formbook: {home} {fh or '—'} ({form_home.get('points', 0)} pts from last 5) versus "
                   f"{away} {fa or '—'} ({form_away.get('points', 0)} pts).")
    # 3) momentum duel
    mi_h = (momentum_home or {}).get("index")
    mi_a = (momentum_away or {}).get("index")
    if mi_h is not None and mi_a is not None:
        who = home if mi_h >= mi_a else away
        out.append(f"Momentum index (0–100) also leans {who}: {mi_h:.0f} to {mi_a:.0f}.")
    # 4) head-to-head
    if h2h and h2h.get("played", 0) >= 3:
        out.append(f"Head-to-head over the last {h2h['played']} meetings in this competition: "
                   f"{h2h.get('home_team_wins', 0)} wins for {home}, {h2h.get('draws', 0)} draws, "
                   f"{h2h.get('away_team_wins', 0)} for {away} — history counts for context, current form counts more.")
    # 5) rest / congestion edge
    if rest_home is not None and rest_away is not None and abs(int(rest_home) - int(rest_away)) >= 3:
        fresher = home if rest_home > rest_away else away
        out.append(f"Scheduling edge: {fresher} have had {max(int(rest_home), int(rest_away))} days to prepare "
                   f"versus {min(int(rest_home), int(rest_away))} for the opposition.")
    # 6) goals outlook + most likely scoreline
    score_txt = f"{top_score[0]}–{top_score[1]} ({top_score[2]:.0%})" if top_score else "—"
    out.append(f"Goals outlook: Over 2.5 at {over_25:.0%}, both teams to score at {btts_yes:.0%}; "
               f"single most likely scoreline {score_txt}.")
    # 7) reliability caution
    if "Low" in (reliability_level or ""):
        out.append("⚠ Data reliability is LOW for this fixture — probabilities carry wider uncertainty than usual.")
    return out
