"""Secret / hygiene scan over tracked files.

Fails (exit 1) if it finds credential-shaped strings, private-key blocks,
a tracked .env file, or unexpectedly large tracked files. Run locally or
in CI:  python scripts/check_secrets.py

The scanner (and its tests) necessarily contain the *patterns*, so those
two files are excluded from scanning by path.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDE_PATHS = {"scripts/check_secrets.py", "tests/test_security.py"}
EXCLUDE_SUFFIXES = {".png", ".jpg", ".jpeg", ".ico", ".jar", ".pdf"}
EXCLUDE_NAMES = {"package-lock.json"}
MAX_BYTES = 2_000_000

PATTERNS: dict[str, re.Pattern] = {
    "github-token": re.compile(r"ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"),
    "openai-style-key": re.compile(r"sk-[A-Za-z0-9]{20,}"),
    "aws-access-key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "private-key-block": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "hardcoded-assignment": re.compile(
        r"""(?:api_key|apikey|secret|password|passwd|access_token)\s*=\s*["'][^"'\n]{8,}["']""",
        re.IGNORECASE),
}


def scan_text(text: str, path: str) -> list[str]:
    findings = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        for rule, pattern in PATTERNS.items():
            if pattern.search(line):
                findings.append(f"{path}:{lineno}: {rule}: {line.strip()[:80]}")
    return findings


def tracked_files() -> list[str]:
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True,
                             text=True, timeout=30, check=True)
        return [ln.strip() for ln in out.stdout.splitlines() if ln.strip()]
    except Exception:
        return [str(p.relative_to(ROOT)) for p in ROOT.rglob("*")
                if p.is_file() and ".git" not in p.parts and "node_modules" not in p.parts
                and "dist" not in p.parts and "build" not in p.parts]


def main() -> int:
    findings: list[str] = []
    files = tracked_files()
    if ".env" in files:
        findings.append(".env is tracked by git (must never happen)")
    for rel in files:
        if rel in EXCLUDE_PATHS or Path(rel).name in EXCLUDE_NAMES:
            continue
        if Path(rel).suffix.lower() in EXCLUDE_SUFFIXES:
            continue
        fpath = ROOT / rel
        try:
            size = fpath.stat().st_size
            if size > MAX_BYTES:
                findings.append(f"{rel}: large tracked file ({size} bytes > {MAX_BYTES})")
            text = fpath.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        findings.extend(scan_text(text, rel))
    if findings:
        print("SECRET/HYGIENE SCAN FAILED:")
        for f in findings:
            print("  !", f)
        return 1
    print(f"Secret scan passed ({len(files)} tracked files checked, no secrets found).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
