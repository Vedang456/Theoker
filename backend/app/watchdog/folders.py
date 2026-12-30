"""The folders Watchdog may list, and the ones never sent."""
from pathlib import Path

from app.core.config import settings
from app.watchdog import indexer
from app.watchdog.errors import WatchdogError
from app.watchdog.rules import system_path


def current() -> dict:
    describe = lambda folders: [{"path": str(f), "exists": f.expanduser().is_dir()} for f in folders]
    return {"watch": describe(settings.watch_folders), "never_send": describe(settings.never_send_folders)}


def save(watch: list[str], never_send: list[str]) -> dict:
    """Check and keep the choice, on this computer."""
    if indexer.progress.running:
        raise WatchdogError(409, "Stop the vector map update before changing folders")
    chosen = {}
    for key, paths in (("watch", watch), ("never_send", never_send)):
        chosen[key] = []
        for raw in paths:
            text = raw.strip()
            if not text:
                continue
            path = Path(text).expanduser()
            if "," in text or not path.is_absolute() or not path.is_dir():
                raise WatchdogError(422, f"Not a folder on this computer: {text}")
            if key == "watch" and system_path(path.resolve()):
                raise WatchdogError(422, f"System folders are never read: {text}")
            if str(path.resolve()) not in chosen[key]:
                chosen[key].append(str(path.resolve()))
    settings.save_folders(chosen["watch"], chosen["never_send"])
    return current()
