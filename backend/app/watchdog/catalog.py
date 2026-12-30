"""Level 1: metadata of watched files. No file content is read here."""
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from app.watchdog.rules import excluded_file, excluded_folder, system_path, wanted_file

@dataclass(frozen=True)
class CatalogEntry:
    path: Path
    name: str
    size: int
    modified: datetime


def scan(folders: list[Path]) -> list[CatalogEntry]:
    """List files under the watched folders. Symbolic links are not followed."""
    entries: list[CatalogEntry] = []
    for folder in folders:
        start = folder.expanduser().resolve()
        if system_path(start):
            continue
        for root, dirs, files in os.walk(start):
            dirs[:] = [d for d in dirs if not excluded_folder(d, Path(root) / d)]
            for name in files:
                path = Path(root) / name
                if excluded_file(name) or not wanted_file(name) or path.is_symlink():
                    continue
                try:
                    stat = path.stat()
                except OSError:
                    continue
                modified = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc)
                entries.append(CatalogEntry(path, name, stat.st_size, modified))
    return entries
