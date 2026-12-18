"""One-command local database backup → data/database/backups/football_<timestamp>.db"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from database.db import backup_db

if __name__ == "__main__":
    path = backup_db()
    print(f"Backup written: {path} ({path.stat().st_size / 1e6:.1f} MB)")
