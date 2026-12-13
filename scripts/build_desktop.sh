#!/usr/bin/env bash
# Build the desktop app for macOS/Linux — run from project root:
#   bash scripts/build_desktop.sh
set -euo pipefail
cd "$(dirname "$0")/.."

python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt pyinstaller pywebview
python3 -m PyInstaller football_intelligence.spec --noconfirm --clean

echo ""
echo "Built: dist/FootballIntelligence/ (run the FootballIntelligence binary inside)"
echo "Zip the whole dist/FootballIntelligence folder to share it."
