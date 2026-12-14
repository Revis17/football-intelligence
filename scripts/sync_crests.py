"""Sync REAL team crests + competition logos from Wikipedia/Wikimedia.

For each team/competition in the local database we look up the Wikipedia
article infobox image (the club crest / league logo) via the REST summary
API, validate it (title-token overlap + filename heuristics, rejecting
stadium/action photos), strip tracking query params, and store the
thumbnail URL in the database with crest_source='wikipedia/wikimedia'.

Logos remain the property of their respective clubs/leagues; URLs are
stored (not copied into the repo) and loaded client-side from Wikimedia.
Nothing is assigned unless it passes validation — otherwise the UI keeps
the monogram-avatar fallback.

Usage:
    python scripts/sync_crests.py                # teams + competitions
    python scripts/sync_crests.py --limit 20     # smoke test
    python scripts/sync_crests.py --competitions-only
"""
from __future__ import annotations

import argparse
import re
import sys
import time
import unicodedata
from pathlib import Path
from urllib.parse import quote

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

HEADERS = {"User-Agent": "FootballIntelligence/1.0 (personal fan project, logo sync; see SECURITY.md)"}
SUMMARY_URL = "https://en.wikipedia.org/api/rest_v1/page/summary/{}"
SEARCH_URL = "https://en.wikipedia.org/w/api.php"

STOPWORDS = {"fc", "afc", "cf", "sc", "sk", "fk", "bk", "ifk", "club", "the", "and",
             "de", "la", "le", "football", "soccer", "calcio", "f", "c", "s", "l"}
REJECT_WORDS = ("stadium", "arena", "panorama", "fans", "crowd", "celebrat", "matchday", "training")
ACCEPT_WORDS = ("crest", "logo", "badge", "emblem", "shield")


def normalize_tokens(text: str) -> set[str]:
    folded = unicodedata.normalize("NFKD", str(text))
    folded = "".join(c for c in folded if not unicodedata.combining(c)).lower()
    tokens = re.findall(r"[a-z0-9]+", folded)
    return {t for t in tokens if t not in STOPWORDS and len(t) > 1 or t.isdigit()}


def candidate_titles(name: str) -> list[str]:
    raw = str(name).strip()
    cands: list[str] = []

    def add(c):
        c = " ".join(c.split())
        if c and c not in cands:
            cands.append(c)

    add(raw)
    stripped = re.sub(r"\s+(FC|AFC|CF|SC|SK|FK|BK|F\.C\.|C\.F\.)\.?$", "", raw, flags=re.IGNORECASE).strip()
    add(stripped)
    # common English-article variants of Italian/German names
    for src, dst in [("Internazionale", "Inter"), ("Milano", "Milan"), ("München", "Munich"),
                     ("Monaco", "Monaco"), ("Athletic Club", "Athletic Bilbao")]:
        if src.lower() in raw.lower():
            add(re.sub(re.escape(src), dst, raw, flags=re.IGNORECASE))
            add(re.sub(re.escape(src), dst, stripped, flags=re.IGNORECASE))
    if not re.search(r"F\.?C\.?$", raw):
        add(raw + " F.C.")
    if stripped != raw:
        add(stripped + " F.C.")
    add(raw.replace(" 1. FC ", " 1. FC "))
    return cands


def clean_thumb_url(url: str | None) -> str | None:
    if not url:
        return None
    return url.split("?")[0]


REJECT_WORDS = REJECT_WORDS + ("painting", "view_of", "entrance", "portrait", "artwork", "drawing")


def validate_crest(team_name: str, canonical_title: str, thumb_url: str | None) -> bool:
    """True only if the summary image plausibly IS this team's crest/logo.

    Stricter rules (after an audit found a painting accepted for a
    single-token team name): a crest/logo/badge/emblem filename word is
    required, OR very strong title overlap (containment>=0.75 AND
    jaccard>=0.5). JPEG photos without a logo word are always rejected.
    """
    url = clean_thumb_url(thumb_url) or ""
    if not url:
        return False
    low = url.lower()
    if any(w in low for w in REJECT_WORDS):
        return False
    team_tokens = normalize_tokens(team_name)
    title_tokens = normalize_tokens(canonical_title)
    if not team_tokens or not title_tokens:
        return False
    inter = team_tokens & title_tokens
    containment = len(inter) / max(1, min(len(team_tokens), len(title_tokens)))
    jaccard = len(inter) / max(1, len(team_tokens | title_tokens))
    has_logo_word = any(w in low for w in ACCEPT_WORDS)
    is_jpeg_photo = (".jpg" in low or ".jpeg" in low) and not has_logo_word
    if is_jpeg_photo:
        return False
    # filename-token overlap catches name variants (Internazionale->Inter Milan)
    from urllib.parse import unquote
    fname_tokens = normalize_tokens(unquote(low.rsplit("/", 1)[-1]))
    fname_containment = (len(team_tokens & fname_tokens) / max(1, min(len(team_tokens), len(fname_tokens)))
                         if fname_tokens else 0.0)
    if has_logo_word and (containment >= 0.5 or fname_containment >= 0.5):
        return True
    if containment >= 0.75 and jaccard >= 0.5:
        return True
    # Filename itself names the club (e.g. FC_Internazionale_Milano_2021.svg
    # for canonical title 'Inter Milan'): all team tokens present in filename.
    return bool(fname_containment >= 0.99 and len(team_tokens & fname_tokens) >= 2)


def _fetch_summary(title: str) -> dict | None:
    url = SUMMARY_URL.format(quote(title.replace(" ", "_")))
    for attempt in range(3):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=30)
        except requests.RequestException:
            return None
        if resp.status_code == 200:
            return resp.json()
        if resp.status_code in (429, 503) and attempt < 2:
            time.sleep(8)  # Wikimedia rate-limit backoff, then retry
            continue
        return None
    return None


def _thumb_of(summary: dict) -> str | None:
    thumb = (summary.get("thumbnail") or {}).get("source")
    if thumb:
        return thumb
    return (summary.get("originalimage") or {}).get("source")


def _search_title(query: str) -> str | None:
    try:
        resp = requests.get(SEARCH_URL, headers=HEADERS, timeout=30, params={
            "action": "opensearch", "search": query, "limit": 1, "namespace": 0, "format": "json"})
        data = resp.json()
        if data and len(data) > 1 and data[1]:
            return data[1][0]
    except Exception:
        return None
    return None


def find_crest(name: str) -> tuple[str | None, str | None]:
    """Returns (crest_url, canonical_title) or (None, None)."""
    for title in candidate_titles(name):
        summary = _fetch_summary(title)
        if not summary:
            continue
        thumb = _thumb_of(summary)
        canonical = summary.get("title") or title
        if validate_crest(name, canonical, thumb):
            return clean_thumb_url(thumb), canonical
    found = _search_title(name)
    if found:
        summary = _fetch_summary(found)
        if summary:
            thumb = _thumb_of(summary)
            canonical = summary.get("title") or found
            if validate_crest(name, canonical, thumb):
                return clean_thumb_url(thumb), canonical
    return None, None


def main() -> int:
    ap = argparse.ArgumentParser(description="Sync team crests + competition logos from Wikipedia")
    ap.add_argument("--limit", type=int, default=0, help="only first N teams (smoke test)")
    ap.add_argument("--competitions-only", action="store_true")
    ap.add_argument("--teams-only", action="store_true")
    ap.add_argument("--delay", type=float, default=0.25)
    args = ap.parse_args()

    from database.db import (load_competitions, load_teams, save_sync_run,
                             upsert_competitions, upsert_teams)

    details: dict = {}
    if not args.teams_only:
        comps = load_competitions()
        comp_records, found = [], 0
        for _, r in comps.iterrows():
            url, _canon = find_crest(str(r["name"]))
            if url:
                found += 1
                comp_records.append({"key": str(r["key"]), "name": str(r["name"]),
                                     "logo_url": url, "logo_source": "wikipedia/wikimedia"})
            time.sleep(args.delay)
        if comp_records:
            upsert_competitions(comp_records)
        details["competitions_with_logo"] = found
        print(f"competitions: {found}/{len(comps)} logos found")

    if not args.competitions_only:
        teams = load_teams()
        team_records, found, done = [], 0, 0
        for _, r in teams.iterrows():
            if r.get("crest_url"):
                continue
            done += 1
            if args.limit and found >= args.limit and done > args.limit * 3:
                break
            url, _canon = find_crest(str(r["name"]))
            if url:
                found += 1
                team_records.append({"name": str(r["name"]), "crest_url": url,
                                     "crest_source": "wikipedia/wikimedia"})
            if done % 100 == 0:
                print(f"  ...{done} teams checked, {found} crests found")
            time.sleep(args.delay)
        if team_records:
            upsert_teams(team_records)
        details["team_crests_found"] = found
        details["teams_checked"] = done
        print(f"teams: {found} crests found of {done} checked")

    save_sync_run("wikipedia-crests", "success", details)
    print("sync_crests:", details)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
