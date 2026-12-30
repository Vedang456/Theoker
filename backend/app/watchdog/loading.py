"""Suggest, preview, load after approval, and release."""
import asyncio
from collections import Counter
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import flow
from app.core.config import settings
from app.models.knowledge_object import KnowledgeObject
from app.models.topic import knowledge_topics
from app.services.forge.categorise import prune_or_reaggregate_nodes
from app.services.forge.chunk import chunk_text
from app.services.forge.extract import file_type
from app.vision.core import mask
from app.watchdog import loader, service
from app.watchdog.errors import WatchdogError
from app.watchdog.listing import loaded_entries, stored_bytes
from app.watchdog.search import search

VECTOR_BYTES = 6144  # rough size of one stored vector with its index
HIDDEN_LABELS = ("SECRET", "HEXKEY", "PASSWORD", "OTP", "ACCOUNT", "CARD", "AADHAAR", "PAN", "PASSPORT", "EMAIL", "PHONE")


def _entry(path: str):
    entry = service.find(path)
    if not entry:
        raise WatchdogError(404, "That file is not in a watched folder")
    return entry


def _read(entry, approved: bool):
    try:
        return loader.load(entry, service.vision(), approved=approved)
    except loader.ApprovalRequired:
        raise WatchdogError(409, "Loading needs your approval")
    except (ValueError, OSError) as e:
        raise WatchdogError(400, str(e))


async def suggest(db: AsyncSession, user_id: UUID, question: str) -> list[dict]:
    """Files that match a question and are not loaded. Nothing is sent."""
    loaded = await loaded_entries(db, user_id)
    # Changed files are offered again; unchanged loaded ones are already searchable.
    current = {
        str(e.path) for e in service.catalog()
        if (ko := loaded.get(str(e.path))) and ko.metadata_.get("watch_mtime") == e.modified.isoformat()
        and ko.metadata_.get("status") == "ready"
    }
    matches = await asyncio.to_thread(search, question, current)
    vision = service.vision()
    flow.record("watchdog", "Searched your folders", f"{len(matches)} file(s) match", source="helios")
    return [
        {
            "path": str(m.entry.path), "name": m.entry.name, "terms": m.terms, "hidden": m.hidden,
            "never_send": not vision.allowed(m.entry.path),
        }
        for m in matches
    ]


def preview(path: str) -> dict:
    """What loading this file would send. Read locally; nothing is sent or stored."""
    entry = _entry(path)
    if not service.vision().allowed(entry.path):
        raise WatchdogError(422, "This folder is marked never send")
    text, masked = _read(entry, approved=True)  # reading locally, to show before approval
    hidden = Counter(part.split("]")[0] for part in masked.text.split("[")[1:])
    flow.record("vision", "Previewed a file", f"{entry.name}: nothing was sent", source="watchdog")
    return {
        "characters": len(text),
        "chunks": len(chunk_text(text)),
        "hidden": {label: hidden[label] for label in HIDDEN_LABELS if hidden[label]},
        "sample": masked.text[:2000],
    }


async def load(db: AsyncSession, user_id: UUID, path: str, approved: bool) -> UUID:
    """Copy an approved file's text into Theoker. The caller starts indexing it."""
    entry = _entry(path)
    text, _ = _read(entry, approved)
    if not text.strip():
        raise WatchdogError(400, "No text could be read from this file")

    loaded = await loaded_entries(db, user_id)
    ko = loaded.get(str(entry.path))
    size = len(text.encode()) + len(chunk_text(text)) * VECTOR_BYTES
    used = sum(stored_bytes(other) for other in loaded.values() if other is not ko)
    if used + size > settings.SPACE_LIMIT_MB * 1024 * 1024:
        raise WatchdogError(409, "Space limit reached. Release some loaded files first.")

    if ko is None:
        ko = KnowledgeObject(user_id=user_id, title=entry.name)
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
    return ko.id


async def release(db: AsyncSession, user_id: UUID, path: str) -> None:
    """Remove Theoker's copy. The file on disk is not touched."""
    ko = (await loaded_entries(db, user_id)).get(path)
    if not ko:
        raise WatchdogError(404, "That file is not loaded")
    topic_ids = (
        await db.execute(select(knowledge_topics.c.topic_id).where(knowledge_topics.c.knowledge_object_id == ko.id))
    ).scalars().all()
    await db.delete(ko)
    await db.flush()
    await prune_or_reaggregate_nodes(db, list(topic_ids))
    flow.record("watchdog", "Released a file", f"{ko.title}: your original is untouched", source="store")
