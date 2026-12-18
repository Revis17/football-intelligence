# Security & Cleanliness

This project is plain, readable source code. This page states exactly what
it does and does not do, and how the audits behind those statements were run.

## What the app does
- Runs a **local** Streamlit server (desktop launcher binds `127.0.0.1` only)
  and stores everything in a **local SQLite file**. No account, no ads.
- Optional network calls, only when **you** trigger them:
  - `data_collection/api_client.py` → football-data.org HTTPS API, **only if**
    you set `FOOTBALL_DATA_API_KEY` in your own `.env` (never committed,
    never hard-coded — verified by grep audit).
  - `scripts/import_openfootball.py` → downloads public-domain text files
    from `raw.githubusercontent.com/openfootball/*` and **parses** them.
    Downloaded content is treated strictly as data — never executed.
- Streamlit usage-statistics collection is disabled (`gatherUsageStats = false`
  in `.streamlit/config.toml`, and `--browser.gatherUsageStats=false` in the launcher).

## What it does NOT do
- No `eval`/`exec`/`os.system`/`shell=True`/`pickle` loading anywhere
  (audited by grep over the whole repo — the only `subprocess` use is the
  desktop launcher starting Streamlit with a fixed argument list, no shell).
- No cryptocurrency mining, no background persistence/services, no autostart,
  no registry/scheduled-task modifications, no browser-extension behaviour.
- No tracking/analytics beacons, no third-party fonts/trackers in the UI.
- No secrets in git: `.env` is gitignored and absent; tracked files contain
  no API keys/passwords (grep-audited). Largest tracked file is ~40 KB —
  no committed binaries (desktop `.exe` / APK builds are gitignored artifacts
  produced by the checked-in PyInstaller spec / Gradle wrapper).

## Dependency audits (re-run commands)
```bash
pip install pip-audit && pip-audit          # Python packages
cd mobile && npm audit --omit=dev           # Node/Capacitor packages
grep -rnE 'eval\(|exec\(|os\.system|shell=True|pickle' --include='*.py' .
```
Latest results (this repo's dependency tree): **npm audit: 0 vulnerabilities**;
pip-audit: previously flagged transitive advisories in tornado/urllib3/pillow/
bleach/certifi/anyio/msgpack/soupsieve — all **upgraded**, with security floors
pinned in `requirements.txt`. Remaining pip-audit findings on the development
machine belong to an unrelated global Jupyter installation, not this app.

## Notes on this machine's audit
Windows Defender custom scan was attempted (`MpCmdRun -ScanType 3`) but
Defender reports *“Product/Feature disabled”* on this PC, so no Defender
verdict could be obtained here. The static audits above (source grep, git
file inventory, dependency audits) found no malicious code or patterns.
On your own machine you can additionally run: right-click the folder →
**Scan with Microsoft Defender** (or your antivirus) before first use.

## Safe defaults (hardened)
- Server binds **127.0.0.1 only** by default (`.streamlit/config.toml`) — the app
  is not exposed to your whole LAN/Wi-Fi unless you explicitly start it with
  `--server.address 0.0.0.0` (needed only for phone-on-same-Wi-Fi access).
- File uploads capped at **10 MB** (`maxUploadSize`), XSRF protection on.
- API client **refuses plain-HTTP** base URLs (keys never sent unencrypted).
- `.gitignore` blocks `.env*` (except the empty example), private keys,
  certificates and logs from ever being committed accidentally.
- CI runs `scripts/check_secrets.py` + `pip-audit` on every push, so a leaked
  credential or a newly vulnerable dependency fails the build visibly.
  Run the same scan locally anytime: `python scripts/check_secrets.py`.

## Deploying publicly — checklist (what YOU need)
The app has **no user accounts, passwords, or personal data** — predictions only.
To put it online safely you need:

1. **A host account with 2FA enabled** (GitHub + Render/VPS provider) — this is
   your most important account; enable two-factor authentication on both.
2. **HTTPS everywhere** — Render gives you an `*.onrender.com` HTTPS URL for free;
   on a VPS the setup script's Caddy block terminates TLS automatically when you
   give it a domain. Never send API keys over plain HTTP (the API client refuses
   non-HTTPS bases, and HSTS is emitted on HTTPS responses).
3. **Secrets only in the host's secret settings** — `FOOTBALL_DATA_API_KEY`
   (optional) and a **random `API_TOKEN`** you generate yourself. Never commit
   them, never paste them in chat/issues. `API_TOKEN` guards the expensive
   endpoints (sync, Monte Carlo, backtest): the web UI prompts for it once on
   first use and keeps it in that browser's local storage only.
   `python -c "import secrets; print(secrets.token_hex(24))"` makes a good one.
4. **Keep the app bound privately** — locally it binds 127.0.0.1; on a VPS the
   systemd service binds 127.0.0.1 behind Caddy (only 80/443 public, firewall on).
   On Render/container hosts bind 0.0.0.0 only behind the platform's TLS proxy.
5. **Backups** — copy `data/database/football.db` somewhere safe regularly
   (the weekly GitHub sync workflow also uploads a snapshot artifact).
6. **Updates** — CI runs `pip-audit` + secret scans on every push; if it goes red
   on a dependency advisory, upgrade that package (`pip install -U <pkg>`), update
   the floor in `requirements.txt`, and redeploy.
7. **If a key ever leaks:** revoke/regenerate it immediately in the host/provider
   dashboard (GitHub tokens: Settings → Developer settings; football-data.org key:
   your account page), then redeploy. History rewriting is rarely needed since
   keys must never be committed in the first place (CI secret-scan enforces this).

Pre-built protections in the app: security headers (CSP, nosniff, frame-deny,
HSTS on HTTPS), localhost default bind, 10 MB upload cap, XSRF on,
telemetry off, HTTPS-only API client, no accounts/PII collected.

## How the website is protected (threat → control)
| Threat | Control in place |
|---|---|
| Clickjacking / frame embedding | `X-Frame-Options: DENY` + CSP `frame-ancestors 'none'` |
| MIME sniffing / content injection | `X-Content-Type-Options: nosniff`, CSP `default-src 'self'` |
| XSS via data feeds | All server-data interpolations HTML-escaped in the frontend; CSP blocks inline scripts |
| Accidental data exposure on LAN | Binds 127.0.0.1 locally; public deploys sit behind the host's HTTPS proxy (HSTS emitted on HTTPS) |
| Brute-force / abuse of expensive endpoints | Per-IP rate limiting (general 120/min; Monte Carlo/backtest/sync/payments 15/min → HTTP 429) + optional `API_TOKEN` shared-secret guard on those endpoints |
| Leaked API keys | Keys only in host secret settings (never git — CI secret-scan blocks commits), HTTPS-only API client, CI `pip-audit` gates dependency updates |
| Oversized/malformed uploads | 10 MB upload cap, validated CSV parsing, parameterized SQL everywhere |
| Data loss | Local SQLite backups (`python scripts/backup_db.py`), weekly GitHub sync workflow uploads a DB snapshot artifact |
| Vulnerability disclosure | `/.well-known/security.txt` → GitHub issues (see below) |

## Reporting a problem
Open a GitHub issue on the repository. Please do not post API keys or tokens
in issues.
