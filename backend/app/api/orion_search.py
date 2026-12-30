"""
Orion — Search Routes.
Keyword, semantic, and hybrid search.

Domain: Orion (Retrieval & Discovery Layer)
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_db, get_current_user
from app.models.knowledge_object import KnowledgeObject
from app.models.user import User
from app.schemas.search import SearchMode, SearchResponse
from app.services.orion import orion_keyword_search, orion_semantic_search, orion_hybrid_search

router = APIRouter()


@router.get("", response_model=SearchResponse)
async def search(
    query: str = Query(..., min_length=1, description="Search query"),
    mode: SearchMode = Query(SearchMode.hybrid, description="Search mode"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Orion search — discover relevant knowledge across the user's knowledge base."""
    if mode == SearchMode.keyword:
        results = await orion_keyword_search(db, query, current_user.id)
    elif mode == SearchMode.semantic:
        results = await orion_semantic_search(db, query, current_user.id)
    else:
        results = await orion_hybrid_search(db, query, current_user.id)

    # Truncate chunk text to a short preview for the search UI. (Helios calls the
    # Orion services directly and receives the full chunk text for RAG context.)
    PREVIEW_LEN = 300
    ids = [r.knowledge_object_id for r in results]
    rows = await db.execute(
        select(KnowledgeObject.id, KnowledgeObject.metadata_).where(
            KnowledgeObject.id.in_(ids), KnowledgeObject.user_id == current_user.id
        )
    )
    paths = {ko_id: (metadata or {}).get("watch_path") for ko_id, metadata in rows}
    for r in results:
        r.path = paths.get(r.knowledge_object_id)
    for r in results:
        if len(r.chunk_text) > PREVIEW_LEN:
            r.chunk_text = r.chunk_text[:PREVIEW_LEN] + "…"

    return SearchResponse(
        query=query,
        mode=mode,
        results=results,
        total=len(results),
    )
