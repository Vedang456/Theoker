"""
Nexus — Knowledge Node Routes (V2.5).

A Knowledge Node is a category/topic that sources are assimilated into — the
user-facing "Knowledge Object". Files are sources nested underneath; the node holds
a synthesized summary. These nodes are the basis for the knowledge graph (V6).

Domain: Nexus (Personal Context Layer)
"""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, delete, and_
from sqlalchemy.orm import aliased

from app.core.deps import get_db, get_current_user
from app.models.user import User
from app.models.topic import Topic, knowledge_topics
from app.models.knowledge_object import KnowledgeObject
from app.schemas.knowledge import (
    NodeOut,
    NodeDetail,
    SourceBrief,
    GraphEdge,
    KnowledgeGraphOut,
    SourceNode,
    NodeSubGraphOut,
)

router = APIRouter()


async def _node_list(db: AsyncSession, user: User) -> list[NodeOut]:
    count_col = func.count(knowledge_topics.c.knowledge_object_id).label("source_count")
    stmt = (
        select(Topic.id, Topic.name, Topic.summary, Topic.updated_at, count_col)
        .join(knowledge_topics, knowledge_topics.c.topic_id == Topic.id)
        .where(Topic.user_id == user.id, Topic.kind == "topic")
        .group_by(Topic.id, Topic.name, Topic.summary, Topic.updated_at)
        .order_by(count_col.desc(), Topic.name.asc())
    )
    result = await db.execute(stmt)
    return [
        NodeOut(id=r.id, name=r.name, summary=r.summary, source_count=r.source_count, updated_at=r.updated_at)
        for r in result.all()
    ]


async def _get_owned_node(db: AsyncSession, node_id: UUID, user: User) -> Topic:
    result = await db.execute(
        select(Topic).where(
            Topic.id == node_id,
            Topic.user_id == user.id,
            Topic.kind == "topic",
        )
    )
    node = result.scalar_one_or_none()
    if not node:
        raise HTTPException(status_code=404, detail="Knowledge node not found")
    return node


@router.get("", response_model=list[NodeOut])
async def list_nodes(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List the user's category nodes (the inbox's primary view)."""
    return await _node_list(db, current_user)


@router.get("/graph", response_model=KnowledgeGraphOut)
async def knowledge_graph(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    The knowledge graph: category nodes + edges between nodes that share a source
    (co-occurrence). Edge weight = number of shared sources. Powers the graph view.
    """
    node_outs = await _node_list(db, current_user)

    kt1 = knowledge_topics.alias("kt1")
    kt2 = knowledge_topics.alias("kt2")
    ta = aliased(Topic)
    tb = aliased(Topic)
    weight_col = func.count().label("weight")
    edge_stmt = (
        select(kt1.c.topic_id.label("a"), kt2.c.topic_id.label("b"), weight_col)
        .select_from(
            kt1.join(
                kt2,
                and_(
                    kt1.c.knowledge_object_id == kt2.c.knowledge_object_id,
                    kt1.c.topic_id < kt2.c.topic_id,
                ),
            )
        )
        .join(ta, ta.id == kt1.c.topic_id)
        .join(tb, tb.id == kt2.c.topic_id)
        .where(ta.user_id == current_user.id, ta.kind == "topic", tb.kind == "topic")
        .group_by(kt1.c.topic_id, kt2.c.topic_id)
    )
    rows = await db.execute(edge_stmt)
    edges = [GraphEdge(source=r.a, target=r.b, weight=r.weight) for r in rows.all()]

    return KnowledgeGraphOut(nodes=node_outs, edges=edges)


@router.get("/{node_id}/graph", response_model=NodeSubGraphOut)
async def node_subgraph(
    node_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    The 'graph inside a graph': drill into one category node. Its sources become
    nodes; two sources are linked when they share an entity (e.g. both mention
    "Docker"), with edge weight = number of shared entities. Powers the drill-down view.
    """
    node = await _get_owned_node(db, node_id, current_user)

    # Sources assimilated into this category node.
    member_rows = await db.execute(
        select(KnowledgeObject)
        .join(knowledge_topics, knowledge_topics.c.knowledge_object_id == KnowledgeObject.id)
        .where(knowledge_topics.c.topic_id == node.id)
        .order_by(KnowledgeObject.created_at.desc())
    )
    members = list(member_rows.scalars().all())
    member_ids = [m.id for m in members]

    # Entity-link count per source (kind='entity'), scoped to this node's members.
    ent_counts: dict[UUID, int] = {}
    if member_ids:
        cnt_rows = await db.execute(
            select(
                knowledge_topics.c.knowledge_object_id,
                func.count(knowledge_topics.c.topic_id).label("cnt"),
            )
            .join(Topic, Topic.id == knowledge_topics.c.topic_id)
            .where(
                knowledge_topics.c.knowledge_object_id.in_(member_ids),
                Topic.kind == "entity",
            )
            .group_by(knowledge_topics.c.knowledge_object_id)
        )
        ent_counts = {r.knowledge_object_id: r.cnt for r in cnt_rows.all()}

    sources = [
        SourceNode(
            id=m.id,
            title=m.title,
            type=m.type,
            summary=m.summary,
            entity_count=ent_counts.get(m.id, 0),
        )
        for m in members
    ]

    # Edges: pairs of this node's sources that share an entity. Weight = shared count.
    edges: list[GraphEdge] = []
    if len(member_ids) > 1:
        kt1 = knowledge_topics.alias("ekt1")
        kt2 = knowledge_topics.alias("ekt2")
        te = aliased(Topic)
        weight_col = func.count().label("weight")
        edge_stmt = (
            select(
                kt1.c.knowledge_object_id.label("a"),
                kt2.c.knowledge_object_id.label("b"),
                weight_col,
            )
            .select_from(
                kt1.join(
                    kt2,
                    and_(
                        kt1.c.topic_id == kt2.c.topic_id,
                        kt1.c.knowledge_object_id < kt2.c.knowledge_object_id,
                    ),
                ).join(te, te.id == kt1.c.topic_id)
            )
            .where(
                kt1.c.knowledge_object_id.in_(member_ids),
                kt2.c.knowledge_object_id.in_(member_ids),
                te.kind == "entity",
            )
            .group_by(kt1.c.knowledge_object_id, kt2.c.knowledge_object_id)
        )
        rows = await db.execute(edge_stmt)
        edges = [GraphEdge(source=r.a, target=r.b, weight=r.weight) for r in rows.all()]

    return NodeSubGraphOut(
        id=node.id, name=node.name, summary=node.summary, sources=sources, edges=edges
    )


@router.get("/{node_id}", response_model=NodeDetail)
async def get_node(
    node_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """A node with the sources assimilated into it."""
    node = await _get_owned_node(db, node_id, current_user)

    rows = await db.execute(
        select(KnowledgeObject)
        .join(knowledge_topics, knowledge_topics.c.knowledge_object_id == KnowledgeObject.id)
        .where(knowledge_topics.c.topic_id == node.id)
        .order_by(KnowledgeObject.created_at.desc())
    )
    sources = [
        SourceBrief(
            id=s.id,
            title=s.title,
            type=s.type,
            summary=s.summary,
            status=(s.metadata_ or {}).get("status", "ready"),
            path=(s.metadata_ or {}).get("watch_path"),
        )
        for s in rows.scalars().all()
    ]
    return NodeDetail(
        id=node.id, name=node.name, summary=node.summary, updated_at=node.updated_at, sources=sources
    )


@router.delete("/{node_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_node(
    node_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Delete a node. Sources that belonged ONLY to this node are removed too (no
    orphaned files left behind); sources shared with other nodes are kept.
    """
    node = await _get_owned_node(db, node_id, current_user)

    member_ids = [
        row[0]
        for row in (
            await db.execute(
                select(knowledge_topics.c.knowledge_object_id).where(
                    knowledge_topics.c.topic_id == node.id
                )
            )
        ).all()
    ]

    # Delete the node — cascade removes its knowledge_topics links.
    await db.delete(node)
    await db.flush()

    # Remove sources that no longer belong to any category node.
    for src_id in member_ids:
        remaining = await db.execute(
            select(func.count())
            .select_from(knowledge_topics)
            .join(Topic, Topic.id == knowledge_topics.c.topic_id)
            .where(
                knowledge_topics.c.knowledge_object_id == src_id,
                Topic.kind == "topic",
            )
        )
        if (remaining.scalar() or 0) == 0:
            await db.execute(delete(KnowledgeObject).where(KnowledgeObject.id == src_id))
