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

## Reporting a problem
Open a GitHub issue on the repository. Please do not post API keys or tokens
in issues.
