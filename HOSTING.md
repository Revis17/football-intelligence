# Hosting Football Intelligence on the web

Pick ONE path. All options run the same codebase; only the classic
Streamlit UI (path A) differs from the premium app (paths B/C).

## A. Free & easiest — Streamlit Community Cloud (classic UI)
1. Go to <https://share.streamlit.io> → **Sign in with GitHub** (free account).
2. **New app** → repository `Revis17/football-intelligence`, branch `main`,
   main file path `app.py` → **Deploy**.
3. You get `https://<your-app>.streamlit.app`. The database starts with the
   synthetic demo league; upload real CSVs on the Historical Database page,
   or add your own data files to the repo's `data/raw/` and re-deploy.
   (Cloud runs the Streamlit UI only — the premium FastAPI frontend needs B/C.)

## B. Free premium app — Render (one-click blueprint)
1. Create a free account at <https://render.com> (sign in with GitHub).
2. **New + → Blueprint** → connect `Revis17/football-intelligence` → **Apply**.
   The included `render.yaml` builds the service and imports all data during
   the build (takes ~5-10 min first time), then serves the premium app.
3. Optional: in the service's **Environment** tab add `FOOTBALL_DATA_API_KEY`
   (free key from football-data.org) for official-API sync.
4. You get `https://football-intelligence.onrender.com`.
   *Free-plan notes:* service sleeps when idle (first visit ~30-60s wake-up);
   filesystem is ephemeral — data re-imports on each deploy (build command).

## C. Persistent premium hosting — any VPS (~$5/mo, e.g. Hetzner/DigitalOcean)
1. Create a small Ubuntu 24.04 VPS; point your domain (optional) A-record at it.
2. SSH in as root and run the setup script (installs Python, app service,
   Caddy HTTPS, firewall, and a **weekly Monday sync cron**):
   ```bash
   curl -sL https://raw.githubusercontent.com/Revis17/football-intelligence/main/deploy/setup_vps.sh | bash
   ```
   (or clone the repo first and run `bash deploy/setup_vps.sh`).
3. Open `https://<your-domain>` (or the server IP for HTTP-only).
   Manage with `systemctl status football-intelligence` /
   `journalctl -u football-intelligence -f`. Back up `data/database/football.db`
   regularly (`python scripts/sync_data.py` + file copy; a downloadable DB
   snapshot artifact is also produced weekly by the GitHub sync workflow).

## Docker (any container host: Render/Railway/Fly/own server)
```bash
docker build -t football-intelligence .
docker run -p 8600:8600 football-intelligence
# one-time data import inside the container:
docker exec <container> python scripts/import_openfootball.py
docker exec <container> python scripts/sync_espn.py
```

## Environment variables
| Variable | Required | Purpose |
|---|---|---|
| `PORT` | On cloud hosts (auto-set) | Port to listen on (local default 8600; presence also switches bind to 0.0.0.0 for cloud) |
| `HOST` | No | Bind address (local default 127.0.0.1) |
| `FOOTBALL_DATA_API_KEY` | No | Optional official-API sync (free key: football-data.org) — set only in the host's secret settings, never in git |

Local runs stay private by default: `python api_server.py` binds 127.0.0.1 only.
See `SECURITY.md` for the full safety model.
