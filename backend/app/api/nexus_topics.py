"""
Nexus — Topic Routes (V2 Knowledge Modeling).

Lists the topics & entities extracted across the user's knowledge base, with the
number of objects tagged by each — the basis for browsing/grouping by topic/domain
and, later, the knowledge graph.

Domain: Nexus (Personal Context Layer)
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.core.deps import get_db, get_current_user
from app.models.user import User
from app.models.topic import Topic, knowledge_topics
from app.schemas.knowledge import TopicWithCount
from app.services.curator import normalize_topics

router = APIRouter()


@router.post("/normalize")
async def normalize(
    dry_run: bool = False,
    threshold: float = 0.78,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Tidy the topic graph: merge near-duplicate category nodes (by local-embedding
    similarity) into a canonical node. dry_run=true reports proposed merges only.
    """
    return await normalize_topics(db, current_user.id, threshold=threshold, dry_run=dry_run)


@router.get("", response_model=list[TopicWithCount])
async def list_topics(
    kind: str | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List the user's topics/entities with how many knowledge objects use each."""
    count_col = func.count(knowledge_topics.c.knowledge_object_id).label("count")
    stmt = (
        select(Topic.id, Topic.name, Topic.kind, count_col)
        .join(knowledge_topics, knowledge_topics.c.topic_id == Topic.id)
        .where(Topic.user_id == current_user.id)
        .group_by(Topic.id, Topic.name, Topic.kind)
        .order_by(count_col.desc(), Topic.name.asc())
    )
    if kind:
        stmt = stmt.where(Topic.kind == kind)

    result = await db.execute(stmt)
    return [
        TopicWithCount(id=row.id, name=row.name, kind=row.kind, count=row.count)
        for row in result.all()
    ]
