"""
Orion — Retrieval & Discovery Layer.
Responsible for locating relevant knowledge across the platform.

Domain: Orion
Responsibilities: Semantic Search, Keyword Search, Hybrid Search, Ranking
Goal: Discover relevant knowledge rather than simply locate documents.
"""
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.knowledge_object import KnowledgeObject
from app.models.document_chunk import DocumentChunk
from app.services.ollama import embed_text
from app.schemas.search import SearchResult


async def orion_keyword_search(
    db: AsyncSession,
    query: str,
    user_id: UUID,
    limit: int = 10,
) -> list[SearchResult]:
    """Orion keyword search — PostgreSQL ILIKE on chunk text, scoped to the user.

    `user_id` is required (no default): scoping must never be accidentally omitted, or a
    caller would search every user's chunks.
    """
    stmt = (
        select(
            DocumentChunk.chunk_text,
            DocumentChunk.knowledge_object_id,
            KnowledgeObject.title,
            KnowledgeObject.type,
            KnowledgeObject.user_id,
        )
        .join(KnowledgeObject, DocumentChunk.knowledge_object_id == KnowledgeObject.id)
        .where(DocumentChunk.chunk_text.ilike(f"%{query}%"))
        .where(KnowledgeObject.user_id == user_id)
    )

    stmt = stmt.limit(limit)
    result = await db.execute(stmt)
    rows = result.all()

    return [
        SearchResult(
            knowledge_object_id=row.knowledge_object_id,
            title=row.title,
            type=row.type,
            chunk_text=row.chunk_text,
            score=1.0,
            user_id=row.user_id,
        )
        for row in rows
    ]


async def orion_semantic_search(
    db: AsyncSession,
    query: str,
    user_id: UUID,
    limit: int = 10,
) -> list[SearchResult]:
    """Orion semantic search — pgvector cosine similarity, scoped to the user.

    `user_id` is required (no default) so a search can never accidentally span all users.
    """
    query_embedding = await embed_text(query)

    stmt = (
        select(
            DocumentChunk.chunk_text,
            DocumentChunk.knowledge_object_id,
            KnowledgeObject.title,
            KnowledgeObject.type,
            KnowledgeObject.user_id,
            DocumentChunk.embedding.cosine_distance(query_embedding).label("distance"),
        )
        .join(KnowledgeObject, DocumentChunk.knowledge_object_id == KnowledgeObject.id)
        .where(DocumentChunk.embedding.isnot(None))
        .where(KnowledgeObject.user_id == user_id)
    )

    stmt = stmt.order_by("distance").limit(limit)
    result = await db.execute(stmt)
    rows = result.all()

    return [
        SearchResult(
            knowledge_object_id=row.knowledge_object_id,
            title=row.title,
            type=row.type,
            chunk_text=row.chunk_text,
            score=round(1.0 - row.distance, 4),
            user_id=row.user_id,
        )
        for row in rows
    ]


async def orion_hybrid_search(
    db: AsyncSession,
    query: str,
    user_id: UUID,
    limit: int = 10,
    semantic_weight: float = 0.7,
) -> list[SearchResult]:
    """
    Orion hybrid search — combines keyword and semantic results.
    Merge, deduplicate, and re-rank with weighted scoring.
    """
    keyword_results = await orion_keyword_search(db, query, user_id, limit=limit * 2)
    semantic_results = await orion_semantic_search(db, query, user_id, limit=limit * 2)

    merged: dict[str, SearchResult] = {}

    for r in keyword_results:
        key = f"{r.knowledge_object_id}:{r.chunk_text[:50]}"
        if key not in merged:
            merged[key] = r
            r.score = (1 - semantic_weight) * r.score
        else:
            merged[key].score += (1 - semantic_weight) * r.score

    for r in semantic_results:
        key = f"{r.knowledge_object_id}:{r.chunk_text[:50]}"
        if key not in merged:
            merged[key] = r
            r.score = semantic_weight * r.score
        else:
            merged[key].score += semantic_weight * r.score

    sorted_results = sorted(merged.values(), key=lambda x: x.score, reverse=True)
    return sorted_results[:limit]
