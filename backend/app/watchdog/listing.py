"""The file list: what is on disk, what is in Theoker, and what can be done with each."""
import asyncio
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer, noload

from app.core.config import settings
from app.models.knowledge_object import KnowledgeObject
from app.services.forge.extract import file_type
from app.watchdog import service

LIST_LIMIT = 300


async def loaded_entries(db: AsyncSession, user_id: UUID) -> dict[str, KnowledgeObject]:
    """Entries read from this computer, by path. Without text or topics: there can be tens of thousands."""
    statement = (
        select(KnowledgeObject)
        .where(KnowledgeObject.user_id == user_id, KnowledgeObject.metadata_["watch_path"].astext.isnot(None))
        .options(defer(KnowledgeObject.content), noload(KnowledgeObject.topics))
    )
    rows = (await db.execute(statement)).scalars()
    return {ko.metadata_["watch_path"]: ko for ko in rows if (ko.metadata_ or {}).get("watch_path")}


def stored_bytes(ko: KnowledgeObject) -> int:
    return (ko.metadata_ or {}).get("stored_bytes", 0)


def state_of(entry, ko: KnowledgeObject | None, vision) -> str:
    if not vision.allowed(entry.path):
        return "never_send"
    if ko:
        status = ko.metadata_.get("status")
        if status == "failed":
            return "failed"
        if status == "processing":
            return "loading"
        return "changed" if ko.metadata_.get("watch_mtime") != entry.modified.isoformat() else "loaded"
    return "cataloged" if file_type(entry.path) else "unsupported"


def actions_for(state: str, in_theoker: bool) -> list[str]:
    actions = []
    if state in ("cataloged", "changed", "failed"):
        actions.append("preview")
    if in_theoker and state not in ("missing", "loading"):
        actions.append("move")
    if in_theoker:
        actions.append("release")
    return actions


def _row(path, name, size, modified, state, ko) -> dict:
    return {
        "path": path, "name": name, "size": size, "modified": modified, "state": state,
        "knowledge_id": str(ko.id) if ko else None,
        "error": ko.metadata_.get("error") if ko else None,
        "actions": actions_for(state, ko is not None),
    }


async def list_files(db: AsyncSession, user_id: UUID, query: str) -> dict:
    """Reads metadata only; no file is opened."""
    loaded = await loaded_entries(db, user_id)
    vision = service.vision()
    entries = await asyncio.to_thread(service.catalog)

    files = [
        _row(str(e.path), e.name, e.size, e.modified.isoformat(), state_of(e, loaded.get(str(e.path)), vision),
             loaded.get(str(e.path)))
        for e in entries
    ]
    on_disk = {f["path"] for f in files}
    files += [_row(path, ko.title, 0, None, "missing", ko) for path, ko in loaded.items() if path not in on_disk]
    if query:
        files = [f for f in files if query.lower() in f["path"].lower()]
    # Loaded files first, then the most recently changed.
    files.sort(key=lambda f: f["modified"] or "", reverse=True)
    files.sort(key=lambda f: f["knowledge_id"] is None)

    return {
        "folders": [{"path": str(f), "exists": f.is_dir()} for f in settings.watch_folders],
        "never_send": [str(f) for f in settings.never_send_folders],
        "cataloged": len(entries),
        "loaded": len(loaded),
        "used_bytes": sum(stored_bytes(ko) for ko in loaded.values()),
        "limit_bytes": settings.SPACE_LIMIT_MB * 1024 * 1024,
        "matching": len(files),
        "files": files[:LIST_LIMIT],
    }
