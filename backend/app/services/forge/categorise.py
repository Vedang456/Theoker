"""Forge: summary, topics and entities for a source, and upkeep of topic nodes."""
import json
import re
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge_object import KnowledgeObject
from app.models.topic import Topic, knowledge_topics
from app.services.llm import chat_completion
from app.vision.core import mask, restore

ENRICH_SYSTEM = (
    "You extract structured metadata from a document. "
    "Respond with ONLY minified JSON and nothing else."
)

ENRICH_PROMPT = """From the document text below, produce a JSON object with exactly these keys:
- "summary": a concise 1-2 sentence summary of what the document is about.
- "topics": an array of 3-6 short subject/domain labels (e.g. "Docker", "Networking"). Title Case, no duplicates.
- "entities": an array of up to 6 specific named things mentioned (tools, technologies, people, organisations).

EXISTING topic labels already in this knowledge base — REUSE an existing label verbatim when it
fits, instead of inventing a near-duplicate (e.g. do NOT add "Containers" if "Containerization"
exists). Only introduce a new topic for a genuinely new concept:
{vocab}

Return ONLY the JSON. Document text:
---
{text}
---"""


def _parse_enrichment_json(raw: str) -> dict:
    """Extract a JSON object from a possibly noisy LLM response."""
    if not raw:
        return {}
    # Strip markdown code fences if present.
    cleaned = re.sub(r"```(?:json)?", "", raw).strip()
    # Grab the first balanced-looking {...} block.
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if not match:
        return {}
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}


def _clean_labels(values, limit: int = 8) -> list[str]:
    """Normalise a list of topic/entity labels: strings, trimmed, deduped, capped."""
    out: list[str] = []
    seen = set()
    if not isinstance(values, list):
        return out
    for v in values:
        if not isinstance(v, str):
            continue
        label = v.strip()
        if not label or len(label) > 60:
            continue
        key = label.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(label)
        if len(out) >= limit:
            break
    return out


async def _attach_topic(db: AsyncSession, ko: KnowledgeObject, name: str, kind: str) -> Topic:
    """Upsert a Topic (per user/name/kind) and link it to the source. Returns the Topic.

    Matching is case-insensitive so "Docker"/"docker" never create two nodes.
    """
    from sqlalchemy import select, insert, func

    result = await db.execute(
        select(Topic).where(
            Topic.user_id == ko.user_id,
            func.lower(Topic.name) == name.lower(),
            Topic.kind == kind,
        )
    )
    topic = result.scalar_one_or_none()
    if topic is None:
        try:
            async with db.begin_nested():
                topic = Topic(user_id=ko.user_id, name=name, kind=kind)
                db.add(topic)
        except IntegrityError:
            # Another file being processed at the same time created it first.
            topic = (await db.execute(
                select(Topic).where(Topic.user_id == ko.user_id, Topic.name == name, Topic.kind == kind)
            )).scalar_one()

    # Link (ignore if the association already exists).
    exists = await db.execute(
        select(knowledge_topics).where(
            knowledge_topics.c.knowledge_object_id == ko.id,
            knowledge_topics.c.topic_id == topic.id,
        )
    )
    if exists.first() is None:
        await db.execute(
            insert(knowledge_topics).values(knowledge_object_id=ko.id, topic_id=topic.id)
        )
    return topic


async def reaggregate_node(db: AsyncSession, topic: Topic) -> None:
    """
    Re-synthesize a category node's summary from its member sources' summaries.
    Lightweight (no LLM): de-duplicated compile of the per-source summaries. This is
    the "category-wise knowledge object" view — info from many files assimilated under
    one topic node.
    """
    from sqlalchemy import select

    rows = (
        await db.execute(
            select(KnowledgeObject.summary)
            .join(knowledge_topics, knowledge_topics.c.knowledge_object_id == KnowledgeObject.id)
            .where(knowledge_topics.c.topic_id == topic.id)
        )
    ).all()

    parts: list[str] = []
    seen = set()
    for (summ,) in rows:
        s = (summ or "").strip()
        if s and s.lower() not in seen:
            seen.add(s.lower())
            parts.append(s)
    if parts:
        topic.summary = " ".join(parts)[:1500]
    topic.updated_at = datetime.now(timezone.utc)


async def prune_or_reaggregate_nodes(db: AsyncSession, topic_ids: list) -> None:
    """
    Maintenance after a source is deleted: for each topic the source belonged to,
    re-summarize the node if it still has sources, otherwise prune the now-empty node.
    Shared by both source-deletion paths (DELETE /knowledge and DELETE /upload) so they
    can never diverge. `topic_ids` must be captured BEFORE the source is deleted.
    """
    from sqlalchemy import select, func

    for tid in topic_ids:
        topic = (await db.execute(select(Topic).where(Topic.id == tid))).scalar_one_or_none()
        if topic is None:
            continue
        remaining = (
            await db.execute(
                select(func.count())
                .select_from(knowledge_topics)
                .where(knowledge_topics.c.topic_id == tid)
            )
        ).scalar() or 0
        if remaining == 0:
            await db.delete(topic)
        elif topic.kind == "topic":
            await reaggregate_node(db, topic)


async def enrich_knowledge_object(db: AsyncSession, ko: KnowledgeObject, content: str) -> dict:
    """
    V2 enrichment: ask the LLM for a summary + topics + entities, persist them.
    Returns a small status dict. Raises only on truly unexpected errors — callers
    treat enrichment as best-effort so a failure never blocks ingestion.
    """
    from sqlalchemy import delete

    from sqlalchemy import select as _select

    existing = (
        await db.execute(
            _select(Topic.name).where(Topic.user_id == ko.user_id, Topic.kind == "topic").order_by(Topic.name)
        )
    ).scalars().all()
    vocab = ", ".join(existing[:50]) if existing else "(none yet — this is the first source)"

    # Mask the whole text before cutting it, so a value is never cut in half.
    masked = mask(content)
    raw = await chat_completion(
        ENRICH_PROMPT.format(text=masked.text[:4000], vocab=vocab),
        system_prompt=ENRICH_SYSTEM,
        source="forge",
    )
    data = _parse_enrichment_json(raw)
    if not data:
        return {"enriched": False, "reason": "could not parse model output"}

    summary = data.get("summary")
    if isinstance(summary, str) and summary.strip():
        ko.summary = restore(summary.strip(), masked.values)

    # Re-link topics from scratch (supports re-processing on edit).
    await db.execute(
        delete(knowledge_topics).where(knowledge_topics.c.knowledge_object_id == ko.id)
    )
    topics = [restore(v, masked.values) for v in _clean_labels(data.get("topics"), limit=6)]
    entities = [restore(v, masked.values) for v in _clean_labels(data.get("entities"), limit=6)]

    category_nodes = [await _attach_topic(db, ko, name, "topic") for name in topics]
    for name in entities:
        await _attach_topic(db, ko, name, "entity")

    # Assimilate this source into each category node's synthesized summary.
    for node in category_nodes:
        await reaggregate_node(db, node)

    return {"enriched": True, "topics": len(topics), "entities": len(entities)}
