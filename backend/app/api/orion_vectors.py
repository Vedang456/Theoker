"""
Orion — Vector map.

A picture of what is in the vector store: every stored chunk as a point, placed by a
2-D projection (PCA) of its embedding, linked to its nearest neighbours.

Domain: Orion (Retrieval & Discovery Layer)
"""
from uuid import UUID

import numpy as np
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.deps import get_current_user, get_db
from app.models.document_chunk import DocumentChunk
from app.models.knowledge_object import KnowledgeObject
from app.models.user import User

router = APIRouter()

# Newest chunks shown. Neighbour search here is all-pairs, so keep it bounded.
MAX_POINTS = 1000


class VectorPoint(BaseModel):
    id: UUID
    source_id: UUID
    title: str
    chunk_index: int
    text: str
    x: float  # -1..1
    y: float  # -1..1


class VectorEdge(BaseModel):
    a: UUID
    b: UUID
    similarity: float  # cosine similarity of the full vectors, not the 2-D distance


class VectorMap(BaseModel):
    points: list[VectorPoint]
    edges: list[VectorEdge]
    total: int
    model: str
    dimensions: int


def project_2d(vectors: np.ndarray) -> np.ndarray:
    """PCA onto the two strongest directions, scaled to fit -1..1."""
    coords = np.zeros((len(vectors), 2))
    if len(vectors) > 1:
        centred = vectors - vectors.mean(axis=0)
        _, _, components = np.linalg.svd(centred, full_matrices=False)
        projected = centred @ components[:2].T
        coords[:, : projected.shape[1]] = projected
    largest = np.abs(coords).max(initial=0)
    return coords / largest if largest > 0 else coords


def nearest_pairs(vectors: np.ndarray, k: int) -> dict[tuple[int, int], float]:
    """Each vector's k closest others by cosine similarity, as undirected pairs."""
    if len(vectors) < 2 or k < 1:
        return {}
    unit = vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-12)
    similarity = unit @ unit.T
    np.fill_diagonal(similarity, -np.inf)
    k = min(k, len(vectors) - 1)
    pairs: dict[tuple[int, int], float] = {}
    for i, row in enumerate(similarity):
        for j in np.argsort(row)[-k:]:
            pairs[(min(i, int(j)), max(i, int(j)))] = float(row[j])
    return pairs


@router.get("/map", response_model=VectorMap)
async def vector_map(
    neighbours: int = Query(2, ge=0, le=8),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """The current user's stored vectors, projected for drawing."""
    owned = (
        select(DocumentChunk, KnowledgeObject.title)
        .join(KnowledgeObject, DocumentChunk.knowledge_object_id == KnowledgeObject.id)
        .where(KnowledgeObject.user_id == current_user.id, DocumentChunk.embedding.isnot(None))
    )
    total = (await db.execute(select(func.count()).select_from(owned.subquery()))).scalar_one()
    rows = (
        await db.execute(
            owned.order_by(KnowledgeObject.created_at.desc(), DocumentChunk.chunk_index).limit(MAX_POINTS)
        )
    ).all()

    vectors = np.array([chunk.embedding for chunk, _ in rows], dtype=np.float64)
    coords = project_2d(vectors) if rows else []

    return VectorMap(
        points=[
            VectorPoint(
                id=chunk.id,
                source_id=chunk.knowledge_object_id,
                title=title,
                chunk_index=chunk.chunk_index,
                text=chunk.chunk_text[:600] + ("…" if len(chunk.chunk_text) > 600 else ""),
                x=float(x),
                y=float(y),
            )
            for (chunk, title), (x, y) in zip(rows, coords)
        ],
        edges=[
            VectorEdge(a=rows[i][0].id, b=rows[j][0].id, similarity=round(score, 4))
            for (i, j), score in nearest_pairs(vectors, neighbours).items()
        ],
        total=total,
        model=settings.OPENAI_EMBED_MODEL,
        dimensions=vectors.shape[1] if rows else 0,
    )
