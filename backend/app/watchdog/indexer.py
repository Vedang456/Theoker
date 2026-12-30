"""
Build and update the vector map from watched files.

Runs only when asked (the Update button or `python -m scripts.index`). No per-file
summaries: files are read under the never-read rules, split, masked and embedded.
A stopped run continues where it left off.
"""
import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from uuid import UUID

from sqlalchemy import select, text as sql

from app.core import flow
from app.core.config import settings
from app.db.session import async_session, engine
from app.models.document_chunk import DocumentChunk
from app.models.knowledge_object import KnowledgeObject
from app.models.topic import knowledge_topics
from app.services.embeddings import EmbeddingError, embed_texts
from app.services.forge.categorise import prune_or_reaggregate_nodes
from app.services.forge.chunk import chunk_text
from app.services.forge.extract import file_type
from app.services import topics
from app.vision.core import Blocked
from app.watchdog import loader, service
from app.watchdog.catalog import CatalogEntry

logger = logging.getLogger("theoker.index")

MAX_BYTES = 2 * 1024 * 1024
BATCH_CHUNKS = 128
TOKENS_PER_MINUTE = 800_000  # kept under the account's limit
VECTOR_BYTES = 6144
LOCK = 746_1001  # one indexing run at a time, across the app and the command line


@dataclass
class Plan:
    new: list[CatalogEntry] = field(default_factory=list)
    changed: list[CatalogEntry] = field(default_factory=list)
    deleted: list[str] = field(default_factory=list)  # paths
    indexed: int = 0


async def status(user_id: UUID, include_code: bool, fresh: bool) -> dict:
    """Is the vector map up to date? Compares names and dates; reads no file."""
    result = {"configured": bool(settings.watch_folders), "progress": progress.__dict__}
    if progress.running or not result["configured"]:
        return result
    plan = await make_plan(user_id, include_code, fresh)
    counts = {"new": len(plan.new), "changed": len(plan.changed), "deleted": len(plan.deleted)}
    async with async_session() as db:
        unassigned = (await topics.status(db, user_id))["unassigned"]
    return result | counts | {
        "unassigned": unassigned, "indexed": plan.indexed, "changes": sum(counts.values()), "first_build": not plan.indexed,
    }


@dataclass
class Progress:
    running: bool = False
    total: int = 0
    done: int = 0
    skipped: int = 0
    removed: int = 0
    error: str | None = None
    stop: bool = False
    stage: str = "files"  # then "topics"


progress = Progress()
_task: asyncio.Task | None = None


def _skipped() -> dict[str, str]:
    """Files already found to be refused or empty: path -> modified time seen."""
    try:
        return json.loads(Path(settings.INDEX_STATE_FILE).read_text())
    except (OSError, ValueError):
        return {}


def _save_skipped(skipped: dict[str, str]) -> None:
    Path(settings.INDEX_STATE_FILE).write_text(json.dumps(skipped))


def rename_skipped(old: str, new: str) -> None:
    """Keep refused files remembered when they are moved."""
    skipped = _skipped()
    moved = {(new + k[len(old):] if k == old or k.startswith(old + "/") else k): v for k, v in skipped.items()}
    if moved != skipped:
        _save_skipped(moved)


async def _known(db, user_id: UUID, paths: list[str] | None = None) -> dict[str, tuple[UUID, str, str]]:
    statement = select(KnowledgeObject.id, KnowledgeObject.metadata_).where(KnowledgeObject.user_id == user_id)
    if paths is not None:
        statement = statement.where(KnowledgeObject.metadata_["watch_path"].astext.in_(paths))
    rows = await db.execute(statement)
    return {
        m["watch_path"]: (ko_id, m.get("watch_mtime", ""), m.get("status", "ready"))
        for ko_id, m in rows
        if m and m.get("watch_path")
    }


async def make_plan(user_id: UUID, include_code: bool, fresh: bool = True) -> Plan:
    """What an update would do. Compares names and dates; no file is opened."""
    folders = [f.expanduser().resolve() for f in settings.watch_folders]
    if not folders:
        raise ValueError("No folders are watched. Set WATCH_FOLDERS in .env and restart.")
    entries = await asyncio.to_thread(service.catalog, fresh)
    async with async_session() as db:
        known = await _known(db, user_id)
    vision, skipped = service.vision(), _skipped()
    plan = Plan(indexed=len(known))
    present = set()
    for entry in entries:
        path, modified = str(entry.path), entry.modified.isoformat()
        if not vision.allowed(entry.path):
            continue
        present.add(path)
        if entry.size > MAX_BYTES or skipped.get(path) == modified:
            continue
        if path in known:
            _, seen, status = known[path]
            if seen != modified or status == "failed":
                plan.changed.append(entry)
        elif include_code or file_type(entry.path) != "code":
            plan.new.append(entry)
    for path in known:
        # An unplugged drive is not the same as deleted files.
        missing_root = any(Path(path).is_relative_to(f) and not f.is_dir() for f in folders)
        if path not in present and not missing_root:
            plan.deleted.append(path)
    # Documents and notes first, so they are searchable while code is still going.
    plan.new.sort(key=lambda e: file_type(e.path) == "code")
    return plan


async def _remove(db, ids: list[UUID]) -> None:
    for ko_id in ids:
        ko = await db.get(KnowledgeObject, ko_id)
        if not ko:
            continue
        topics = (
            await db.execute(select(knowledge_topics.c.topic_id).where(knowledge_topics.c.knowledge_object_id == ko_id))
        ).scalars().all()
        await db.delete(ko)
        await db.flush()
        await prune_or_reaggregate_nodes(db, list(topics))


def _prepare(entry: CatalogEntry) -> tuple[str, list[str]] | None:
    """Read and split one file, or None if it is not to be indexed."""
    try:
        content, _ = loader.load(entry, service.vision(), approved=True)
        content = content.replace("\x00", "")  # PostgreSQL text cannot hold NUL
        chunks = chunk_text(content)
    except (ValueError, OSError, Blocked):
        return None
    except Exception:  # a damaged file must not end the run
        logger.warning("Could not read %s", entry.path, exc_info=True)
        return None
    return (content, chunks) if chunks else None


async def _embed(chunks: list[str]) -> list[list[float]]:
    started = time.monotonic()
    for wait in (20, 40, 60, None):  # embed_texts itself only retries for a few seconds
        try:
            vectors = await embed_texts(chunks)
            break
        except EmbeddingError as e:
            if wait is None or not (e.status == 429 or e.status >= 500):
                raise
            await asyncio.sleep(wait)
    pause = sum(map(len, chunks)) / 4 / TOKENS_PER_MINUTE * 60 - (time.monotonic() - started)
    if pause > 0:
        await asyncio.sleep(pause)
    return vectors


async def _store(user_id: UUID, group: list[tuple], limit: int, used: int) -> int:
    """Embed a group of files together, then save them. Returns the new space used."""
    if not group:
        return used
    try:
        vectors = await _embed([c for _, _, chunks in group for c in chunks])
    except EmbeddingError as e:
        if e.status != 400 or len(group) == 1:
            raise
        for item in group:  # find the file the provider rejects
            used = await _store(user_id, [item], limit, used)
        return used
    async with async_session() as db:
        known = await _known(db, user_id, [str(entry.path) for entry, _, _ in group])
        offset = 0
        for entry, content, chunks in group:
            size = len(content.encode()) + len(chunks) * VECTOR_BYTES
            if used + size > limit:
                await db.commit()
                raise ValueError("Space limit reached. Raise SPACE_LIMIT_MB to continue.")
            used += size
            if str(entry.path) in known:
                await _remove(db, [known[str(entry.path)][0]])
            ko = KnowledgeObject(
                user_id=user_id, title=entry.name, type=file_type(entry.path), content=content,
                metadata_={
                    "status": "ready", "origin": "watchdog", "indexed": "bulk",
                    "watch_path": str(entry.path), "watch_mtime": entry.modified.isoformat(),
                    "stored_bytes": size, "chunk_count": len(chunks),
                },
            )
            ko.chunks = [
                DocumentChunk(chunk_text=c, chunk_index=i, embedding=vectors[offset + i])
                for i, c in enumerate(chunks)
            ]
            offset += len(chunks)
            db.add(ko)
        await db.commit()
    progress.done += len(group)
    return used


async def run(user_id: UUID, include_code: bool) -> Progress:
    """Do one update. Safe to run again after a stop or a failure."""
    async with engine.connect() as lock:
        if not await lock.scalar(sql("SELECT pg_try_advisory_lock(:k)"), {"k": LOCK}):
            progress.running, progress.error = False, "Another indexing run is already going."
            return progress
        try:
            progress.__dict__.update(Progress(running=True).__dict__)
            plan = await make_plan(user_id, include_code)
            todo = plan.new + plan.changed
            progress.total = len(todo)
            skipped = _skipped()
            async with async_session() as db:
                known = await _known(db, user_id)
                await _remove(db, [known[p][0] for p in plan.deleted if p in known])
                await db.commit()
                progress.removed = len(plan.deleted)
                rows = await db.execute(select(KnowledgeObject.metadata_).where(KnowledgeObject.user_id == user_id))
                used = sum((m or {}).get("stored_bytes", 0) for (m,) in rows)
            limit = settings.SPACE_LIMIT_MB * 1024 * 1024
            flow.record("watchdog", "Updating the vector map", f"{len(todo)} file(s)", source="you")

            group: list[tuple] = []
            for entry in todo:
                if progress.stop:
                    break
                prepared = await asyncio.to_thread(_prepare, entry)
                if prepared is None:
                    skipped[str(entry.path)] = entry.modified.isoformat()
                    progress.skipped += 1
                    if str(entry.path) in known:  # it may no longer be kept
                        async with async_session() as db:
                            await _remove(db, [known[str(entry.path)][0]])
                            await db.commit()
                    continue
                group.append((entry, *prepared))
                if sum(len(chunks) for _, _, chunks in group) >= BATCH_CHUNKS:
                    used = await _store(user_id, group, limit, used)
                    group = []
                    _save_skipped(skipped)
            used = await _store(user_id, group, limit, used)
            _save_skipped(skipped)
            flow.record("store", "Vector map updated", f"{progress.done} file(s)", source="forge")
            if not progress.stop:  # the same step keeps the topics current
                progress.stage = "topics"
                async with async_session() as db:
                    await topics.place_new(db, user_id)
        except (EmbeddingError, ValueError) as e:
            progress.error = getattr(e, "message", str(e))
        except Exception as e:
            logger.exception("Indexing failed")
            progress.error = str(e)[:300]
        finally:
            progress.running = False
            await lock.execute(sql("SELECT pg_advisory_unlock(:k)"), {"k": LOCK})
    return progress


def start(user_id: UUID, include_code: bool) -> bool:
    """Run in the background of the API process. False if already running."""
    global _task
    if _task and not _task.done():
        return False
    progress.__dict__.update(Progress(running=True).__dict__)
    _task = asyncio.create_task(run(user_id, include_code))
    return True
