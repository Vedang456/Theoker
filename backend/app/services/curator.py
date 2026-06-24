"""
Curator — topic normalization (V2.5).

Keeps the knowledge graph tidy by merging near-duplicate category nodes
(e.g. "Containers" → "Containerization"). Similarity is judged on the LOCAL
embedding model (free, no rate limit), so this can run on demand without
touching the hosted chat budget.
"""
import math
from uuid import UUID

from sqlalchemy import select, insert, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.topic import Topic, knowledge_topics
from app.services.ollama import embed_text
from app.services.forge import reaggregate_node


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


async def merge_topics(db: AsyncSession, src: Topic, tgt: Topic) -> None:
    """Move src's source links onto tgt, re-summarize tgt, then delete src."""
    obj_ids = [
        r[0]
        for r in (
            await db.execute(
                select(knowledge_topics.c.knowledge_object_id).where(
                    knowledge_topics.c.topic_id == src.id
                )
            )
        ).all()
    ]
    for oid in obj_ids:
        exists = await db.execute(
            select(knowledge_topics).where(
                knowledge_topics.c.knowledge_object_id == oid,
                knowledge_topics.c.topic_id == tgt.id,
            )
        )
        if exists.first() is None:
            await db.execute(
                insert(knowledge_topics).values(knowledge_object_id=oid, topic_id=tgt.id)
            )
    await db.delete(src)  # cascade removes src's remaining links
    await db.flush()
    await reaggregate_node(db, tgt)


async def normalize_topics(
    db: AsyncSession,
    user_id: UUID,
    threshold: float = 0.78,
    dry_run: bool = False,
) -> dict:
    """
    Cluster category nodes by embedding similarity and merge each cluster into its
    largest member (most sources; ties → shortest name). Returns the merges (and the
    similar pairs found). dry_run=True only reports, makes no changes.
    """
    rows = (
        await db.execute(
            select(Topic, func.count(knowledge_topics.c.knowledge_object_id).label("cnt"))
            .join(knowledge_topics, knowledge_topics.c.topic_id == Topic.id)
            .where(Topic.user_id == user_id, Topic.kind == "topic")
            .group_by(Topic.id)
        )
    ).all()
    topics = [(t, cnt) for (t, cnt) in rows]
    if len(topics) < 2:
        return {"merges": [], "pairs": [], "threshold": threshold}

    embs = [await embed_text(t.name) for t, _ in topics]
    n = len(topics)

    parent = list(range(n))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    pairs = []
    for i in range(n):
        for j in range(i + 1, n):
            s = _cosine(embs[i], embs[j])
            if s >= threshold:
                parent[find(i)] = find(j)
                pairs.append({"a": topics[i][0].name, "b": topics[j][0].name, "sim": round(s, 3)})

    clusters: dict[int, list[int]] = {}
    for i in range(n):
        clusters.setdefault(find(i), []).append(i)

    merges = []
    for members in clusters.values():
        if len(members) < 2:
            continue
        members.sort(key=lambda i: (-topics[i][1], len(topics[i][0].name)))
        canon_i, others = members[0], members[1:]
        merges.append({
            "into": topics[canon_i][0].name,
            "merged": [topics[o][0].name for o in others],
        })
        if not dry_run:
            for o in others:
                await merge_topics(db, topics[o][0], topics[canon_i][0])

    if not dry_run:
        await db.commit()

    return {"merges": merges, "pairs": pairs, "threshold": threshold}
