"""One-command 'keep everything updated' for Football Intelligence.

Steps (each a subprocess, failures reported but do not stop the rest):
  1. ESPN sync      — current-season results/fixtures/logos (no key needed)
  2. openfootball   — historical results backfill (public domain, no key)
  3. football-data.org API sync per registered competition — ONLY if
     FOOTBALL_DATA_API_KEY is set (in environment or .env file): teams
     with official crests + matches. Without a key this step is skipped
     with a clear message (never fakes an API sync).
  4. Local registry rebuild (teams/competitions from the merged database;
     provider crests already stored are preserved).

Usage:
    python scripts/update_all.py
    python scripts/update_all.py --skip-openfootball
    python scripts/update_all.py --api-competitions ucl premier_league
    python scripts/update_all.py --crests        # also top up Wikipedia crests (slow)
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except Exception:
    pass

from data_collection.european_leagues import api_competitions  # noqa: E402


def build_steps(skip_espn: bool = False, skip_openfootball: bool = False,
                api_competitions: list[str] | None = None,
                crests: bool = False, has_api_key: bool | None = None) -> list[tuple[str, list[str]]]:
    """Pure step builder (unit-testable without running anything)."""
    if has_api_key is None:
        has_api_key = bool(os.environ.get("FOOTBALL_DATA_API_KEY"))
    py = sys.executable
    steps: list[tuple[str, list[str]]] = []
    if not skip_espn:
        steps.append(("espn-current-season", [py, str(ROOT / "scripts" / "sync_espn.py")]))
    if not skip_openfootball:
        steps.append(("openfootball-history", [py, str(ROOT / "scripts" / "import_openfootball.py")]))
    if has_api_key:
        keys = api_competitions or [c["key"] for c in api_competitions_list()]
        for key in keys:
            steps.append((f"api:{key}", [py, str(ROOT / "scripts" / "sync_data.py"),
                                          "--source", "api", "--competition", key]))
    if crests:
        steps.append(("crest-topup", [py, str(ROOT / "scripts" / "sync_crests.py"), "--delay", "0.8"]))
    steps.append(("registry-rebuild", [py, str(ROOT / "scripts" / "sync_data.py")]))
    return steps


def api_competitions_list() -> list[dict]:
    return api_competitions()


def main() -> int:
    ap = argparse.ArgumentParser(description="Update all football data (ESPN + openfootball + API + registry)")
    ap.add_argument("--skip-espn", action="store_true")
    ap.add_argument("--skip-openfootball", action="store_true")
    ap.add_argument("--api-competitions", nargs="*", default=None,
                    help="registry keys to sync via API (default: all registered)")
    ap.add_argument("--crests", action="store_true", help="also run the Wikipedia crest top-up (slow)")
    args = ap.parse_args()

    has_key = bool(os.environ.get("FOOTBALL_DATA_API_KEY"))
    if not has_key:
        print("ℹ FOOTBALL_DATA_API_KEY not set — API step skipped (ESPN + openfootball still update fully).")
        print("  Get a free key at football-data.org → Register, then put it in .env:")
        print("  FOOTBALL_DATA_API_KEY=your_key_here")
    steps = build_steps(args.skip_espn, args.skip_openfootball, args.api_competitions,
                        crests=args.crests, has_api_key=has_key)
    results: dict[str, str] = {}
    started = time.time()
    for label, cmd in steps:
        print(f"\n=== {label} ===")
        proc = subprocess.run(cmd, cwd=str(ROOT))
        results[label] = "ok" if proc.returncode == 0 else f"exit {proc.returncode}"
        print(f"--- {label}: {results[label]}")
    elapsed = round(time.time() - started)
    try:
        from database.db import save_sync_run
        status = "success" if all(v == "ok" for v in results.values()) else "partial"
        save_sync_run("update_all", status, {"steps": results, "seconds": elapsed,
                                             "api_key_configured": has_key})
    except Exception as exc:
        print("warn: could not record sync run:", exc)
    print(f"\nupdate_all done in {elapsed}s: {results}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
