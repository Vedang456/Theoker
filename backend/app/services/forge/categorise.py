"""Forge: upkeep of topic nodes when sources go. Topics are built in services/topics.py."""
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.topic import Topic, knowledge_topics


async def prune_or_reaggregate_nodes(db: AsyncSession, topic_ids: list) -> None:
    """
    After a source is deleted: remove any topic it leaves empty. Shared by every
    deletion path. `topic_ids` must be captured BEFORE the source is deleted.
    """
    for tid in topic_ids:
        topic = (await db.execute(select(Topic).where(Topic.id == tid))).scalar_one_or_none()
        if topic is None:
            continue
        remaining = await db.scalar(
            select(func.count()).select_from(knowledge_topics).where(knowledge_topics.c.topic_id == tid)
        )
        if not remaining:
            await db.delete(topic)
        else:
            topic.updated_at = datetime.now(timezone.utc)
