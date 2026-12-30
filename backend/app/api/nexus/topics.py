"""
Nexus — Topic Routes.

Topics are built from the vector map (services/topics.py), only when asked.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, get_db
from app.models.topic import Topic, knowledge_topics
from app.models.user import User
from app.schemas.knowledge import TopicWithCount
from app.services import topics

router = APIRouter()


@router.get("/status")
async def topic_status(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """How many indexed files are not in a topic yet."""
    return await topics.status(db, current_user.id)


@router.post("/build")
async def build_topics(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """
    Group the vector map into topics and name them, replacing the old ones. Sends the
    names and short masked excerpts of a few files per group to the chat model.
    """
    try:
        return await topics.build(db, current_user.id)
    except topics.Busy as e:
        raise HTTPException(409, str(e))


@router.get("", response_model=list[TopicWithCount])
async def list_topics(
    kind: str | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List the user's topics with how many files each holds."""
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
    return [TopicWithCount(id=r.id, name=r.name, kind=r.kind, count=r.count) for r in result.all()]
