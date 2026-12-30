"""
Nexus — Knowledge Object Routes.
CRUD for knowledge objects (notes, documents).

Domain: Nexus (Personal Context Layer)
Forge integration: background ingestion pipeline

V1 is single-user-flat: knowledge objects belong directly to the user.
"""
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.core.deps import get_db, get_current_user
from app.models.user import User
from app.models.knowledge_object import KnowledgeObject
from app.models.topic import Topic, knowledge_topics
from app.schemas.knowledge import KnowledgeCreate, KnowledgePatch, KnowledgeResponse, TopicOut, SourceBrief
from app.services.forge.categorise import prune_or_reaggregate_nodes, reaggregate_node
from app.services.forge.pipeline import forge_knowledge_object
from app.db.session import async_session

router = APIRouter()
logger = logging.getLogger("theoker.forge")


def _to_response(ko: KnowledgeObject) -> KnowledgeResponse:
    """Map a KnowledgeObject to its response schema (incl. V2 topics)."""
    return KnowledgeResponse(
        id=ko.id,
        user_id=ko.user_id,
        title=ko.title,
        type=ko.type,
        content=ko.content,
        summary=ko.summary,
        source_path=ko.source_path,
        metadata_=ko.metadata_,
        created_at=ko.created_at,
        updated_at=ko.updated_at,
        status=ko.metadata_.get("status", "ready") if ko.metadata_ else "ready",
        topics=[TopicOut(id=t.id, name=t.name, kind=t.kind) for t in ko.topics],
    )


async def _run_forge_pipeline(knowledge_object_id: UUID):
    """Run the Forge pipeline in a background task with its own DB session."""
    async with async_session() as db:
        try:
            await forge_knowledge_object(db, knowledge_object_id)
        except Exception:
            # forge_knowledge_object already persists status="failed"; log so the
            # failure is observable instead of silently swallowed.
            logger.exception("Forge pipeline failed for %s", knowledge_object_id)


async def _get_owned_knowledge(db: AsyncSession, knowledge_id: UUID, user: User) -> KnowledgeObject:
    """Fetch a knowledge object that belongs to the user, or 404."""
    result = await db.execute(
        select(KnowledgeObject).where(
            KnowledgeObject.id == knowledge_id,
            KnowledgeObject.user_id == user.id,
        )
    )
    ko = result.scalar_one_or_none()
    if not ko:
        raise HTTPException(status_code=404, detail="Knowledge object not found")
    return ko


@router.get("", response_model=list[KnowledgeResponse])
async def list_knowledge(
    type: str | None = None,
    topic_id: UUID | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List the current user's knowledge objects, optionally filtered by type or topic."""
    stmt = select(KnowledgeObject).where(KnowledgeObject.user_id == current_user.id)
    if type:
        stmt = stmt.where(KnowledgeObject.type == type)
    if topic_id:
        stmt = stmt.join(
            knowledge_topics, knowledge_topics.c.knowledge_object_id == KnowledgeObject.id
        ).where(knowledge_topics.c.topic_id == topic_id)

    stmt = stmt.order_by(KnowledgeObject.created_at.desc())
    result = await db.execute(stmt)
    kos = result.scalars().all()

    return [_to_response(ko) for ko in kos]


@router.get("/uncategorized", response_model=list[SourceBrief])
async def list_uncategorized(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Sources not yet assimilated into any category node (e.g. still processing, or
    enrichment failed/was rate-limited). Surfaced so uploads are never invisible.
    """
    categorized = (
        select(knowledge_topics.c.knowledge_object_id)
        .join(Topic, Topic.id == knowledge_topics.c.topic_id)
        .where(Topic.kind == "topic")
    )
    stmt = (
        select(KnowledgeObject)
        .where(
            KnowledgeObject.user_id == current_user.id,
            KnowledgeObject.id.notin_(categorized),
            # Files indexed in bulk are not an inbox: there can be tens of thousands.
            KnowledgeObject.metadata_["indexed"].astext.is_distinct_from("bulk"),
        )
        .order_by(KnowledgeObject.created_at.desc())
    )
    rows = (await db.execute(stmt)).scalars().all()
    return [
        SourceBrief(
            id=s.id, title=s.title, type=s.type, summary=s.summary,
            status=(s.metadata_ or {}).get("status", "ready"),
        )
        for s in rows
    ]


@router.post("/{knowledge_id}/reprocess", response_model=KnowledgeResponse)
async def reprocess_knowledge(
    knowledge_id: UUID,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Re-run the Forge pipeline on a source (retry chunking/embedding + categorisation)."""
    ko = await _get_owned_knowledge(db, knowledge_id, current_user)
    ko.metadata_ = {**(ko.metadata_ or {}), "status": "processing"}
    await db.flush()
    background_tasks.add_task(_run_forge_pipeline, ko.id)
    return _to_response(ko)


@router.post("", response_model=KnowledgeResponse, status_code=status.HTTP_201_CREATED)
async def create_note(
    req: KnowledgeCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a knowledge object (note). Triggers Forge pipeline in background."""
    ko = KnowledgeObject(
        user_id=current_user.id,
        title=req.title,
        type=req.type,
        content=req.content,
        metadata_={"status": "processing"},
    )
    db.add(ko)
    await db.flush()
    await db.refresh(ko)

    background_tasks.add_task(_run_forge_pipeline, ko.id)

    response = _to_response(ko)
    response.status = "processing"
    return response


@router.get("/{knowledge_id}", response_model=KnowledgeResponse)
async def get_knowledge(
    knowledge_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a knowledge object by ID."""
    ko = await _get_owned_knowledge(db, knowledge_id, current_user)
    return _to_response(ko)


@router.patch("/{knowledge_id}", response_model=KnowledgeResponse)
async def update_knowledge(
    knowledge_id: UUID,
    req: KnowledgePatch,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update a knowledge object (edit note). Re-triggers Forge pipeline on content change."""
    ko = await _get_owned_knowledge(db, knowledge_id, current_user)

    if req.title is not None:
        ko.title = req.title
    if req.content is not None:
        ko.content = req.content
        ko.metadata_ = {**(ko.metadata_ or {}), "status": "processing"}
        background_tasks.add_task(_run_forge_pipeline, ko.id)

    await db.flush()
    await db.refresh(ko)

    return _to_response(ko)


@router.delete("/{knowledge_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_knowledge(
    knowledge_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Delete a SOURCE (file/note) and its chunks. Category nodes are not deleted directly —
    they evolve: each affected node is re-summarized from its remaining sources, and a
    node left with no sources is pruned automatically.
    """
    ko = await _get_owned_knowledge(db, knowledge_id, current_user)

    # Topics this source contributed to (before deletion).
    topic_ids = [
        r[0]
        for r in (
            await db.execute(
                select(knowledge_topics.c.topic_id).where(
                    knowledge_topics.c.knowledge_object_id == ko.id
                )
            )
        ).all()
    ]

    await db.delete(ko)  # cascades chunks + knowledge_topics links
    await db.flush()

    # Maintain each affected node: re-aggregate if it still has sources, else prune it.
    await prune_or_reaggregate_nodes(db, topic_ids)
