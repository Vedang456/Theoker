"""
Move or rename from the app: the disk (mover.py) and the database kept in step.

The text and vectors are untouched, so nothing is re-embedded.
"""
import asyncio
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from sqlalchemy import or_, select, text as sql
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer, noload

from app.core import flow
from app.core.config import settings
from app.models.knowledge_object import KnowledgeObject
from app.watchdog import indexer, mover, service
from app.watchdog.errors import WatchdogError
from app.watchdog.rules import is_code

FOLDER_WARNING = (
    "Everything in this folder goes with it, including files Theoker does not read, such as .env or .git. "
    "Programs that expect it here may stop working."
)
CODE_WARNING = "This is a code file. Moving or renaming it can break imports."


def options(path: str) -> dict:
    """What can be moved or renamed for this file: the file, or a folder above it."""
    source = Path(path)
    roots = [f.expanduser().resolve() for f in settings.watch_folders]
    inside = lambda p: any(p != r and p.is_relative_to(r) for r in roots)
    if not inside(source) or not source.is_file():
        raise WatchdogError(404, "That file is no longer in a watched folder")

    def target(p: Path, kind: str) -> dict:
        extension = p.suffix if kind == "file" else ""
        warning = FOLDER_WARNING if kind == "folder" else CODE_WARNING if is_code(p.name) else None
        return {
            "path": str(p), "kind": kind, "name": p.name, "parent": str(p.parent),
            "stem": p.name[: len(p.name) - len(extension)], "extension": extension, "warning": warning,
        }

    return {"targets": [target(source, "file"), *(target(p, "folder") for p in source.parents if inside(p))]}


def _mtime(path: Path) -> str:
    return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat()


async def move(db: AsyncSession, user_id: UUID, path: str, folder: str) -> dict:
    return await _relocate(db, user_id, path, folder, Path(path).name, "move")


async def rename(db: AsyncSession, user_id: UUID, path: str, name: str) -> dict:
    return await _relocate(db, user_id, path, str(Path(path).parent), name, "rename")


async def _relocate(db: AsyncSession, user_id: UUID, path: str, folder: str, name: str, action: str) -> dict:
    if indexer.progress.running or not await db.scalar(
        sql("SELECT pg_try_advisory_xact_lock(:k)"), {"k": indexer.LOCK}
    ):
        raise WatchdogError(409, "Wait for the vector map update to finish, or stop it")
    watch_path = KnowledgeObject.metadata_["watch_path"].astext
    rows = (
        await db.execute(
            select(KnowledgeObject)
            .where(
                KnowledgeObject.user_id == user_id,
                or_(watch_path == path, watch_path.startswith(path.rstrip("/") + "/", autoescape=True)),
            )
            .options(defer(KnowledgeObject.content), noload(KnowledgeObject.topics))
        )
    ).scalars().all()
    if not rows:
        raise WatchdogError(404, "Only files in Theoker, and folders holding them, can be moved")
    if any(ko.metadata_.get("status") == "processing" for ko in rows):
        raise WatchdogError(409, "A file there is still loading")

    source = Path(path)
    try:
        target = mover.plan_move(source, folder, name)
        kind = "folder" if source.is_dir() else "file"
        before = None if kind == "folder" else _mtime(source)
        await asyncio.to_thread(mover.move, source, target)
    except mover.MoveRefused as e:
        raise WatchdogError(422, str(e))
    try:
        for ko in rows:
            metadata = dict(ko.metadata_)
            metadata["watch_path"] = str(target) + metadata["watch_path"][len(str(source)):]
            if kind == "file":
                # A copy to another drive may round the date; a pending edit stays pending.
                if metadata.get("watch_mtime") == before:
                    metadata["watch_mtime"] = _mtime(target)
                if ko.title == source.name:
                    ko.title = target.name
            ko.metadata_ = metadata
        await db.commit()
    except Exception:
        await asyncio.to_thread(mover.move, target, source)
        raise
    indexer.rename_skipped(str(source), str(target))
    service.forget()
    verb = "Moved" if action == "move" else "Renamed"
    flow.record("watchdog", f"{verb} a {kind}", f"{source.name} → {target.name}", source="you")
    return {
        "from": str(source), "to": str(target), "kind": kind, "files": len(rows),
        # What to call to put it back.
        "undo": {"action": action, "path": str(target), "value": str(source.parent) if action == "move" else source.name},
    }
