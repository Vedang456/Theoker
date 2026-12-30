"""Watchdog as configured on this computer: which folders, and what Vision keeps in."""
import time
from pathlib import Path

from app.core.config import settings
from app.vision import Vision
from app.watchdog.catalog import CatalogEntry, scan
from app.watchdog.rules import excluded_below


def vision() -> Vision:
    return Vision(settings.never_send_folders)


CACHE_SECONDS = 60
_cache: tuple[tuple, float, list[CatalogEntry]] | None = None


def catalog(fresh: bool = False) -> list[CatalogEntry]:
    """The file list. Walking a home folder takes seconds, so it is reused for a minute."""
    global _cache
    folders = settings.watch_folders
    key = tuple(map(str, folders))
    if not fresh and _cache and _cache[0] == key and time.monotonic() - _cache[1] < CACHE_SECONDS:
        return _cache[2]
    entries = scan(folders)
    _cache = (key, time.monotonic(), entries)
    return entries


def forget() -> None:
    """Drop the cached list, after something on disk was changed by the app."""
    global _cache
    _cache = None


def find(path: str) -> CatalogEntry | None:
    """An entry for `path` only if Watchdog itself would list it."""
    return next((e for e in catalog() if str(e.path) == path), None)


def may_send(metadata: dict | None) -> bool:
    """False for loaded content that the rules or never-send folders now keep in."""
    path = (metadata or {}).get("watch_path")
    if not path:
        return True
    # Also holds back content loaded before a rule existed.
    return vision().allowed(Path(path)) and not excluded_below(Path(path), settings.watch_folders)
