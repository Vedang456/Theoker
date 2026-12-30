"""
Orion — Vector map (logic; the route is api/orion/vectors.py).

A picture of what is in the vector store: one dot per file (the mean of its chunk
vectors), placed in 2-D by PCA down to 50 dimensions and then t-SNE on cosine
distance, so files about similar things sit together.

Domain: Orion (Retrieval & Discovery Layer)
"""
import asyncio
import hashlib
import logging
from collections import Counter
from pathlib import Path
from uuid import UUID

import numpy as np
from pgvector.sqlalchemy import Vector
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.document_chunk import DocumentChunk
from app.models.knowledge_object import KnowledgeObject
from app.models.topic import Topic, knowledge_topics

logger = logging.getLogger("theoker.vectors")

PERPLEXITY = 30.0
SEED = 42
_lock = asyncio.Lock()  # one layout at a time


class VectorPoint(BaseModel):
    id: UUID  # the file's entry
    title: str
    path: str | None = None
    folder: str
    kind: str  # extension
    topic: str = "not in a topic"
    chunks: int
    text: str  # start of the file
    x: float  # -1..1
    y: float  # -1..1


class Group(BaseModel):
    value: str
    count: int


class VectorMap(BaseModel):
    points: list[VectorPoint]
    total_chunks: int
    model: str
    dimensions: int
    method: str
    groups: dict[str, list[Group]] = {}  # per field, biggest first


def project_2d(vectors: np.ndarray) -> tuple[np.ndarray, str]:
    """Place vectors in 2-D, scaled to fit -1..1. Returns the method used."""
    n = len(vectors)
    coords, method = np.zeros((n, 2)), "none"
    if n > 1:
        from sklearn.decomposition import PCA

        # PCA first keeps t-SNE fast and stable on 1536 dimensions.
        k = min(50, n - 1, vectors.shape[1])
        reduced = PCA(n_components=k, random_state=SEED).fit_transform(vectors)
        if n >= 8 and k >= 2:
            from sklearn.manifold import TSNE

            coords = TSNE(
                n_components=2, metric="cosine", init="pca", random_state=SEED,
                perplexity=max(2.0, min(PERPLEXITY, (n - 1) / 3)),
            ).fit_transform(reduced)
            method = "t-SNE"
        else:  # too few for t-SNE
            coords[:, : min(2, k)] = reduced[:, :2]
            method = "PCA"
    coords = coords - coords.mean(axis=0) if n else coords
    largest = np.abs(coords).max(initial=0)
    return (coords / largest if largest > 0 else coords), method


def _layout(key: str, vectors: np.ndarray) -> tuple[np.ndarray, str]:
    """The layout, kept on disk: it only changes when the set of files does."""
    cache = Path(settings.MAP_CACHE_FILE)
    try:
        with np.load(cache) as saved:
            if str(saved["key"]) == key:
                return saved["coords"], str(saved["method"])
    except (OSError, ValueError, KeyError):
        pass
    coords, method = project_2d(vectors)
    try:
        with open(cache, "wb") as out:
            np.savez(out, key=key, coords=coords, method=method)
    except OSError:
        logger.warning("Could not save the map layout", exc_info=True)
    return coords, method


def folder_of(path: str | None) -> str:
    """Up to two folder levels under the watched folder, for colouring and filtering."""
    if not path:
        return "added by hand"
    parent = Path(path).parent
    for root in settings.watch_folders:
        root = root.expanduser().resolve()
        if parent.is_relative_to(root):
            return "/".join(parent.relative_to(root).parts[:2]) or root.name
    return str(parent)


def _groups(points: list[VectorPoint], field: str) -> list[Group]:
    totals = Counter(getattr(p, field) for p in points)
    return [Group(value=v, count=n) for v, n in sorted(totals.items(), key=lambda item: (-item[1], item[0]))]


async def file_vectors(db: AsyncSession, user_id: UUID) -> list:
    """Each of the user's files as one vector: the mean of its chunks."""
    mine = (
        select(
            DocumentChunk.knowledge_object_id.label("id"),
            func.avg(DocumentChunk.embedding, type_=Vector(1536)).label("mean"),
            func.count().label("chunks"),
        )
        .join(KnowledgeObject, DocumentChunk.knowledge_object_id == KnowledgeObject.id)
        .where(KnowledgeObject.user_id == user_id, DocumentChunk.embedding.isnot(None))
        .group_by(DocumentChunk.knowledge_object_id)
        .order_by(DocumentChunk.knowledge_object_id)
    )
    return (await db.execute(mine)).all()


async def build_map(db: AsyncSession, user_id: UUID) -> VectorMap:
    """The user's files, placed for drawing."""
    rows = await file_vectors(db, user_id)
    if not rows:
        return VectorMap(points=[], total_chunks=0, model=settings.OPENAI_EMBED_MODEL, dimensions=0, method="none")

    ids = [r.id for r in rows]
    details = {
        ko_id: (title, kind, metadata or {})
        for ko_id, title, kind, metadata in await db.execute(
            select(KnowledgeObject.id, KnowledgeObject.title, KnowledgeObject.type, KnowledgeObject.metadata_)
            .where(KnowledgeObject.user_id == user_id)
        )
    }
    starts = dict(
        (await db.execute(
            select(DocumentChunk.knowledge_object_id, func.substr(DocumentChunk.chunk_text, 1, 400))
            .join(KnowledgeObject, DocumentChunk.knowledge_object_id == KnowledgeObject.id)
            .where(KnowledgeObject.user_id == user_id, DocumentChunk.chunk_index == 0)
        )).all()
    )
    vectors = np.array([r.mean for r in rows], dtype=np.float32)
    # Moving or renaming a file keeps its ID, so the layout is reused.
    key = hashlib.sha256(" ".join(f"{r.id}:{r.chunks}" for r in rows).encode()).hexdigest()
    async with _lock:
        coords, method = await asyncio.to_thread(_layout, key, vectors)

    topic_of = dict((await db.execute(
        select(knowledge_topics.c.knowledge_object_id, Topic.name)
        .join(Topic, Topic.id == knowledge_topics.c.topic_id)
        .where(Topic.user_id == user_id, Topic.kind == "topic")
    )).all())
    points = []
    for ko_id, row, (x, y) in zip(ids, rows, coords):
        title, type_, metadata = details[ko_id]
        path = metadata.get("watch_path")
        points.append(VectorPoint(
            id=ko_id, title=title, path=path, folder=folder_of(path),
            kind=Path(path or title).suffix.lower() or type_,
            topic=topic_of.get(ko_id, "not in a topic"), chunks=row.chunks, text=starts.get(ko_id, ""), x=float(x), y=float(y),
        ))
    return VectorMap(
        points=points, total_chunks=sum(r.chunks for r in rows), model=settings.OPENAI_EMBED_MODEL,
        dimensions=vectors.shape[1], method=method,
        groups={field: _groups(points, field) for field in ("topic", "folder", "kind")},
    )
