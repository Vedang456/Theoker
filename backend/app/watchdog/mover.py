"""
Move or rename a file or folder on this computer, only when asked.

Never overwrites, stays inside the watched folders, keeps a file's type, and never
takes anything out of a never-send folder.
"""
import os
import shutil
from pathlib import Path

from app.core.config import BACKEND_DIR, settings
from app.watchdog import service
from app.watchdog.rules import excluded_below, excluded_folder, system_path, wanted_file


class MoveRefused(ValueError):
    pass


def _roots(folders: list[Path]) -> list[Path]:
    return [f.expanduser().resolve() for f in folders]


def _inside(path: Path, roots: list[Path]) -> bool:
    return any(path != r and path.is_relative_to(r) for r in roots)


def _docker(name: str) -> bool:
    lower = name.lower()
    return lower == "dockerfile" or lower.startswith("dockerfile.") or lower.endswith(".dockerfile")


def plan_move(source: Path, folder: str, name: str) -> Path:
    """Where `source` would end up, or MoveRefused with the reason. Changes nothing."""
    name = name.strip()
    if not name or name in (".", "..") or "/" in name or "\x00" in name:
        raise MoveRefused("That is not a valid name")
    destination = Path(folder.strip()).expanduser()
    if not destination.is_absolute():
        raise MoveRefused("Give the full folder path, or one starting with ~")

    roots = _roots(settings.watch_folders)
    if source.is_symlink() or not source.exists() or source.resolve() != source:
        raise MoveRefused("It is no longer there, or is reached through a link")
    if not _inside(source, roots):
        raise MoveRefused("Only things inside the watched folders can be moved")

    target = destination.resolve() / name
    if target == source:
        raise MoveRefused("That is where it already is")
    if not _inside(target, roots) or system_path(target):
        raise MoveRefused("The destination must be inside the watched folders")
    if os.path.lexists(target):
        raise MoveRefused(f"Something called {name} is already there")

    never_send = _roots(settings.never_send_folders)
    if source.is_dir():
        if target.is_relative_to(source):
            raise MoveRefused("A folder cannot be moved into itself")
        protected = [*roots, *never_send, BACKEND_DIR.parent]
        if any(p == source or p.is_relative_to(source) for p in protected):
            raise MoveRefused("This folder holds Theoker, a watched folder or a never-send folder")
        # A file that would be read there stands in for the folder's contents.
        if excluded_folder(name) or excluded_below(target / "x.md", settings.watch_folders):
            raise MoveRefused("Theoker never reads that place, so its files would drop out of the map")
    else:
        same_type = target.suffix.lower() == source.suffix.lower() or (_docker(source.name) and _docker(name))
        if not same_type:
            raise MoveRefused(f"The file type cannot change: keep {source.suffix or 'the name as a Dockerfile'}")
        if not wanted_file(name) or excluded_below(target, settings.watch_folders):
            raise MoveRefused("Theoker never reads that name or place, so the file would drop out of the map")

    vision = service.vision()
    if not vision.allowed(source) and vision.allowed(target):
        raise MoveRefused("It is in a never-send folder and cannot be moved out of it")
    return target


def _copy_new(source: Path, target: Path) -> None:
    """Copy to a file that must not exist yet."""
    with open(source, "rb") as src, open(target, "xb") as out:
        try:
            shutil.copyfileobj(src, out)
            out.flush()
            os.fsync(out.fileno())
            shutil.copystat(source, target)
        except BaseException:
            os.unlink(target)
            raise


def move(source: Path, target: Path) -> None:
    """Move without ever replacing anything."""
    created = [p for p in (target.parent, *target.parent.parents) if not p.exists()]
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            if os.path.lexists(target):
                raise FileExistsError(target)
            os.rename(source, target)  # refused by the system across drives
        else:
            try:
                os.link(source, target)  # fails if the name is taken; rename would overwrite
            except FileExistsError:
                raise
            except OSError:  # another drive, or one without links
                _copy_new(source, target)
            try:
                os.unlink(source)
            except OSError:
                os.unlink(target)
                raise
    except OSError as e:
        for folder in created:
            try:
                folder.rmdir()
            except OSError:
                break
        raise MoveRefused(f"Could not move it: {e.strerror or 'already exists'}") from e
