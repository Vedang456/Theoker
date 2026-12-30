"""
Watchdog routes: list watched files, preview, load after approval, release.

Domain: Watchdog, secured by Vision.
"""
import asyncio
from app.watchdog.rules import system_path
from collections import Counter
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer, noload

from app.api.nexus_knowledge import _run_forge_pipeline
from app.core import flow
from app.core.config import settings
from app.core.deps import get_current_user, get_db, require_local
from app.models.knowledge_object import KnowledgeObject
from app.models.topic import knowledge_topics
from app.models.user import User
from app.services.forge.categorise import prune_or_reaggregate_nodes
from app.services.forge.chunk import chunk_text
from app.services.forge.extract import file_type
from app.vision.core import mask
from app.watchdog import indexer, loader, service
from app.watchdog.search import search

router = APIRouter(dependencies=[Depends(require_local)])

# Rough size of one stored vector with its index.
VECTOR_BYTES = 6144
LIST_LIMIT = 300


class FileRequest(BaseModel):
    path: str


class SuggestRequest(BaseModel):
    question: str


class LoadRequest(FileRequest):
    approved: bool = False


async def _loaded(db: AsyncSession, user: User) -> dict[str, KnowledgeObject]:
    # Without file text or topics: there can be tens of thousands of rows.
    statement = (
        select(KnowledgeObject)
        .where(KnowledgeObject.user_id == user.id, KnowledgeObject.metadata_["watch_path"].astext.isnot(None))
        .options(defer(KnowledgeObject.content), noload(KnowledgeObject.topics))
    )
    rows = (await db.execute(statement)).scalars()
    return {ko.metadata_["watch_path"]: ko for ko in rows if (ko.metadata_ or {}).get("watch_path")}


def _stored_bytes(ko: KnowledgeObject) -> int:
    return (ko.metadata_ or {}).get("stored_bytes", 0)


def _state(entry, ko: KnowledgeObject | None, vision) -> str:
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


def _entry_or_404(path: str):
    entry = service.find(path)
    if not entry:
        raise HTTPException(404, "That file is not in a watched folder")
    return entry


def _read(entry, approved: bool):
    try:
        return loader.load(entry, service.vision(), approved=approved)
    except loader.ApprovalRequired:
        raise HTTPException(409, "Loading needs your approval")
    except (ValueError, OSError) as e:
        raise HTTPException(400, str(e))


@router.get("")
async def list_files(
    q: str = "",
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """The catalog. Reads metadata only; no file is opened."""
    loaded = await _loaded(db, current_user)
    vision = service.vision()
    entries = await asyncio.to_thread(service.catalog)

    def row(path, name, size, modified, state, ko):
        return {
            "path": path, "name": name, "size": size, "modified": modified, "state": state,
            "knowledge_id": str(ko.id) if ko else None,
            "error": ko.metadata_.get("error") if ko else None,
        }

    files = [
        row(str(e.path), e.name, e.size, e.modified.isoformat(), _state(e, loaded.get(str(e.path)), vision),
            loaded.get(str(e.path)))
        for e in entries
    ]
    on_disk = {f["path"] for f in files}
    files += [
        row(path, ko.title, 0, None, "missing", ko) for path, ko in loaded.items() if path not in on_disk
    ]
    if q:
        files = [f for f in files if q.lower() in f["path"].lower()]
    # Loaded files first, then the most recently changed.
    files.sort(key=lambda f: f["modified"] or "", reverse=True)
    files.sort(key=lambda f: f["knowledge_id"] is None)

    return {
        "folders": [{"path": str(f), "exists": f.is_dir()} for f in settings.watch_folders],
        "never_send": [str(f) for f in settings.never_send_folders],
        "cataloged": len(entries),
        "loaded": len(loaded),
        "used_bytes": sum(_stored_bytes(ko) for ko in loaded.values()),
        "limit_bytes": settings.SPACE_LIMIT_MB * 1024 * 1024,
        "matching": len(files),
        "files": files[:LIST_LIMIT],
    }


class IndexRequest(BaseModel):
    include_code: bool = False


class Folders(BaseModel):
    watch: list[str]
    never_send: list[str] = []


def _folder_list() -> dict:
    describe = lambda folders: [{"path": str(f), "exists": f.expanduser().is_dir()} for f in folders]
    return {"watch": describe(settings.watch_folders), "never_send": describe(settings.never_send_folders)}


@router.get("/folders")
async def get_folders():
    return _folder_list()


@router.put("/folders")
async def set_folders(req: Folders):
    """Choose what Watchdog may list, and what is never sent. Kept on this computer."""
    if indexer.progress.running:
        raise HTTPException(409, "Stop the vector map update before changing folders")
    chosen = {}
    for key, paths in (("watch", req.watch), ("never_send", req.never_send)):
        chosen[key] = []
        for raw in paths:
            text = raw.strip()
            if not text:
                continue
            path = Path(text).expanduser()
            if "," in text or not path.is_absolute() or not path.is_dir():
                raise HTTPException(422, f"Not a folder on this computer: {text}")
            if key == "watch" and system_path(path.resolve()):
                raise HTTPException(422, f"System folders are never read: {text}")
            if str(path.resolve()) not in chosen[key]:
                chosen[key].append(str(path.resolve()))
    settings.save_folders(chosen["watch"], chosen["never_send"])
    return _folder_list()


@router.get("/index")
async def index_status(include_code: bool = False, fresh: bool = False, current_user: User = Depends(get_current_user)):
    """Is the vector map up to date? Compares names and dates; reads no file."""
    status = {"configured": bool(settings.watch_folders), "progress": indexer.progress.__dict__}
    if indexer.progress.running or not status["configured"]:
        return status
    plan = await indexer.make_plan(current_user.id, include_code, fresh)
    return status | {
        "indexed": plan.indexed, "new": len(plan.new), "changed": len(plan.changed), "deleted": len(plan.deleted),
    }


@router.post("/index", status_code=202)
async def index_start(req: IndexRequest, current_user: User = Depends(get_current_user)):
    """Build or update the vector map. Only ever started by you."""
    if not settings.watch_folders:
        raise HTTPException(400, "No folders are watched. Set WATCH_FOLDERS in .env and restart.")
    if not indexer.start(current_user.id, req.include_code):
        raise HTTPException(409, "The vector map is already being updated")
    return {"started": True}


@router.post("/index/stop", status_code=202)
async def index_stop():
    indexer.progress.stop = True
    return {"stopping": True}


@router.post("/suggest")
async def suggest(
    req: SuggestRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Files on this computer that match a question and are not loaded. Nothing is sent."""
    loaded = await _loaded(db, current_user)
    # Changed files are offered again; unchanged loaded ones are already searchable.
    current = {
        str(e.path) for e in service.catalog()
        if (ko := loaded.get(str(e.path))) and ko.metadata_.get("watch_mtime") == e.modified.isoformat()
        and ko.metadata_.get("status") == "ready"
    }
    matches = await asyncio.to_thread(search, req.question, current)
    vision = service.vision()
    flow.record("watchdog", "Searched your folders", f"{len(matches)} file(s) match", source="helios")
    return [
        {
            "path": str(m.entry.path), "name": m.entry.name, "terms": m.terms, "hidden": m.hidden,
            "never_send": not vision.allowed(m.entry.path),
        }
        for m in matches
    ]


@router.post("/preview")
async def preview(req: FileRequest):
    """What loading this file would send. Read locally; nothing is sent or stored."""
    entry = _entry_or_404(req.path)
    if not service.vision().allowed(entry.path):
        raise HTTPException(422, "This folder is marked never send")
    text, masked = _read(entry, approved=True)  # reading locally, to show before approval
    hidden = Counter(part.split("]")[0] for part in masked.text.split("[")[1:])
    labels = ("SECRET", "HEXKEY", "PASSWORD", "OTP", "ACCOUNT", "CARD", "AADHAAR", "PAN", "PASSPORT", "EMAIL", "PHONE")
    flow.record("vision", "Previewed a file", f"{entry.name}: nothing was sent", source="watchdog")
    return {
        "characters": len(text),
        "chunks": len(chunk_text(text)),
        "hidden": {label: hidden[label] for label in labels if hidden[label]},
        "sample": masked.text[:2000],
    }


@router.post("/load", status_code=202)
async def load_file(
    req: LoadRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Level 2: copy a file's text into Theoker and index it. Needs `approved`."""
    entry = _entry_or_404(req.path)
    text, _ = _read(entry, req.approved)
    if not text.strip():
        raise HTTPException(400, "No text could be read from this file")

    loaded = await _loaded(db, current_user)
    ko = loaded.get(str(entry.path))
    size = len(text.encode()) + len(chunk_text(text)) * VECTOR_BYTES
    used = sum(_stored_bytes(other) for other in loaded.values() if other is not ko)
    if used + size > settings.SPACE_LIMIT_MB * 1024 * 1024:
        raise HTTPException(409, "Space limit reached. Release some loaded files first.")

    if ko is None:
        ko = KnowledgeObject(user_id=current_user.id, title=entry.name)
        db.add(ko)
    ko.type = file_type(entry.path)
    ko.content = text
    # No source_path: Forge deletes that file after ingestion, and this is your original.
    ko.metadata_ = {
        "status": "processing",
        "origin": "watchdog",
        "watch_path": str(entry.path),
        "watch_mtime": entry.modified.isoformat(),
        "stored_bytes": size,
    }
    await db.flush()
    await db.commit()  # the background job opens its own session
    flow.record("watchdog", "You approved a file", f"{entry.name} handed to Forge", source="you")
    background_tasks.add_task(_run_forge_pipeline, ko.id)
    return {"knowledge_id": str(ko.id), "status": "processing"}


@router.post("/release", status_code=204)
async def release(
    req: FileRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Remove Theoker's copy. The file on disk is not touched."""
    ko = (await _loaded(db, current_user)).get(req.path)
    if not ko:
        raise HTTPException(404, "That file is not loaded")
    topic_ids = (
        await db.execute(
            select(knowledge_topics.c.topic_id).where(knowledge_topics.c.knowledge_object_id == ko.id)
        )
    ).scalars().all()
    await db.delete(ko)
    await db.flush()
    await prune_or_reaggregate_nodes(db, list(topic_ids))
    flow.record("watchdog", "Released a file", f"{ko.title}: your original is untouched", source="store")
