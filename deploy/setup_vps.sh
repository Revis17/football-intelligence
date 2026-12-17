#!/usr/bin/env bash
# One-shot VPS setup (Ubuntu 24.04): Python venv + app service + Caddy HTTPS.
# Usage on a fresh VPS (as root):
#   curl -sL https://raw.githubusercontent.com/Revis17/football-intelligence/main/deploy/setup_vps.sh | bash
# Or after cloning:  bash deploy/setup_vps.sh
# You will be prompted for the repo URL (pre-filled) and an optional domain.
set -euo pipefail

REPO_URL="${REPO_URL:-https://github.com/Revis17/football-intelligence.git}"
APP_DIR="${APP_DIR:-/opt/football-intelligence}"
read -rp "Git repo URL [$REPO_URL]: " IN || true; [ -n "${IN:-}" ] && REPO_URL="$IN"
read -rp "Domain for HTTPS (leave empty for IP-only HTTP): " DOMAIN || true

export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y git python3 python3-venv python3-pip ufw caddy || apt-get install -y git python3 python3-venv python3-pip ufw

if [ ! -d "$APP_DIR/.git" ]; then
  git clone "$REPO_URL" "$APP_DIR"
fi
cd "$APP_DIR"
python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# secrets file (never committed): API token + optional provider key placeholder
ENV_FILE="$APP_DIR/.env"
if [ ! -f "$ENV_FILE" ]; then
  TOKEN="$(openssl rand -hex 24)"
  cat > "$ENV_FILE" <<EOF
API_TOKEN=$TOKEN
FOOTBALL_DATA_API_KEY=
EOF
  chmod 600 "$ENV_FILE"
  echo "Generated API_TOKEN in $ENV_FILE (chmod 600). Use it in the X-API-Token header for sync/monte-carlo/backtest calls."
  echo "Add your free football-data.org key to FOOTBALL_DATA_API_KEY in that file (optional)."
fi

echo "Importing historical data (a few minutes)..."
python scripts/import_openfootball.py
python scripts/sync_espn.py || true
python scripts/sync_data.py || true

# systemd service (binds localhost; Caddy is the public face)
cat > /etc/systemd/system/football-intelligence.service <<'UNIT'
[Unit]
Description=Football Intelligence premium web app
After=network.target

[Service]
WorkingDirectory=/opt/football-intelligence
Environment=PORT=8600
Environment=HOST=127.0.0.1
EnvironmentFile=-/opt/football-intelligence/.env
ExecStart=/opt/football-intelligence/.venv/bin/uvicorn api_server:app --host 127.0.0.1 --port 8600
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now football-intelligence

# weekly data refresh (Mondays 06:00): re-import results + rebuild registries
CRON_LINE="0 6 * * 1 cd $APP_DIR && .venv/bin/python scripts/import_openfootball.py >> /var/log/football-sync.log 2>&1 && .venv/bin/python scripts/sync_espn.py >> /var/log/football-sync.log 2>&1 && .venv/bin/python scripts/sync_data.py >> /var/log/football-sync.log 2>&1"
(crontab -l 2>/dev/null | grep -v football-intelligence || true; echo "$CRON_LINE") | crontab -

# Caddy reverse proxy (+ automatic HTTPS when a domain is given)
if [ -n "${DOMAIN:-}" ]; then
  cat > /etc/caddy/Caddyfile <<CADDY
$DOMAIN {
    reverse_proxy 127.0.0.1:8600
}
CADDY
else
  cat > /etc/caddy/Caddyfile <<'CADDY'
:80 {
    reverse_proxy 127.0.0.1:8600
}
CADDY
fi
systemctl reload caddy || systemctl restart caddy

ufw allow OpenSSH || ufw allow 22
ufw allow 80
ufw allow 443
ufw --force enable || true

echo ""
echo "Done. App service: systemctl status football-intelligence"
if [ -n "${DOMAIN:-}" ]; then echo "Website: https://$DOMAIN"; else echo "Website: http://$(hostname -I | awk '{print $1}')"; fi
echo "Logs: journalctl -u football-intelligence -f   |   Sync log: /var/log/football-sync.log"
