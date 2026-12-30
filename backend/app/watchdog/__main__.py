"""Show what Watchdog would catalog:  python -m app.watchdog [FOLDER ...]

Lists metadata only. Nothing is read, stored or sent.
"""
import sys
from pathlib import Path

from app.core.config import settings
from app.watchdog.catalog import scan

folders = [Path(a) for a in sys.argv[1:]] or settings.watch_folders
if not folders:
    sys.exit("Name a folder, or set WATCH_FOLDERS in .env")

entries = scan(folders)
for entry in entries[:20]:
    print(f"{entry.size:>12}  {entry.modified:%Y-%m-%d}  {entry.path}")
print(f"{len(entries)} files cataloged")
