"""
Forge — Knowledge Construction Layer.
Transforms raw information into structured Knowledge Objects.

Domain: Forge
Responsibilities: Text extraction, chunking, embedding generation, KO processing.
Input: PDF, DOCX, TXT, Markdown
Output: Structured Knowledge Objects with embedded chunks
"""
import os
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

import fitz  # PyMuPDF
from docx import Document as DocxDocument
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.knowledge_object import KnowledgeObject
from app.models.document_chunk import DocumentChunk
from app.models.topic import Topic, knowledge_topics
from app.services.ollama import embed_text
from app.services.llm import chat_completion


# ─────────────────────────────────────
# Supported file types
# ─────────────────────────────────────
# Maps a file extension → normalized Knowledge Object `type` label.
# Anything text-extractable lives here. Binary media (images/audio/video) is
# deliberately deferred to the Multimodal milestone (Roadmap V5).

EXTENSION_TYPE_MAP = {
    # Rich documents
    ".pdf": "pdf",
    ".docx": "docx",
    ".odt": "odt",
    ".rtf": "rtf",
    # Plain text / markup
    ".txt": "txt",
    ".md": "md",
    ".markdown": "md",
    ".rst": "txt",
    ".log": "txt",
    ".csv": "csv",
    ".tsv": "txt",
    ".json": "json",
    ".yaml": "txt",
    ".yml": "txt",
    ".xml": "txt",
    ".ini": "txt",
    ".toml": "txt",
    ".html": "html",
    ".htm": "html",
    # Source code (ingested as text)
    ".py": "code",
    ".js": "code",
    ".jsx": "code",
    ".ts": "code",
    ".tsx": "code",
    ".java": "code",
    ".c": "code",
    ".h": "code",
    ".cpp": "code",
    ".cc": "code",
    ".go": "code",
    ".rs": "code",
    ".rb": "code",
    ".php": "code",
    ".sh": "code",
    ".sql": "code",
    ".css": "code",
    ".scss": "code",
}

# Types extracted by reading the file as UTF-8 text.
PLAINTEXT_TYPES = {"txt", "md", "csv", "json", "html", "code"}


# ─────────────────────────────────────
# Text Extraction (Forge input processing)
# ─────────────────────────────────────

def extract_text_from_pdf(file_path: str) -> str:
    """Extract text from a PDF using PyMuPDF."""
    doc = fitz.open(file_path)
    text = ""
    for page in doc:
        text += page.get_text()
    doc.close()
    return text


def extract_text_from_docx(file_path: str) -> str:
    """Extract text from a DOCX file."""
    doc = DocxDocument(file_path)
    return "\n".join([para.text for para in doc.paragraphs])


def extract_text_from_odt(file_path: str) -> str:
    """Extract text from an ODT (OpenDocument / LibreOffice) file."""
    from odf.opendocument import load
    from odf import text as odf_text
    from odf.teletype import extractText

    doc = load(file_path)
    paragraphs = doc.getElementsByType(odf_text.P)
    return "\n".join(extractText(p) for p in paragraphs)


def extract_text_from_rtf(file_path: str) -> str:
    """Extract plain text from an RTF file."""
    from striprtf.striprtf import rtf_to_text

    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        return rtf_to_text(f.read())


def extract_text_from_plaintext(file_path: str) -> str:
    """Read a text-like file as UTF-8 (lenient on decode errors)."""
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def extract_text_from_file(file_path: str, file_type: str) -> str:
    """Extract text based on the normalized knowledge object type."""
    if file_type == "pdf":
        return extract_text_from_pdf(file_path)
    if file_type == "docx":
        return extract_text_from_docx(file_path)
    if file_type == "odt":
        return extract_text_from_odt(file_path)
    if file_type == "rtf":
        return extract_text_from_rtf(file_path)
    if file_type in PLAINTEXT_TYPES:
        return extract_text_from_plaintext(file_path)
    raise ValueError(f"Text extraction not supported for type: {file_type}")


# ─────────────────────────────────────
# Chunking (Forge text segmentation)
# ─────────────────────────────────────

def chunk_text(text: str, chunk_size: int = 512, overlap: int = 64) -> list[str]:
    """
    Split text into overlapping chunks by word count.
    Default: 512 words per chunk, 64-word overlap.
    """
    words = text.split()
    chunks = []
    start = 0

    while start < len(words):
        end = start + chunk_size
        chunk = " ".join(words[start:end])
        if chunk.strip():
            chunks.append(chunk)
        start = end - overlap

    return chunks


# ─────────────────────────────────────
# Knowledge Modeling (V2) — summary, topics, entities via LLM
# ─────────────────────────────────────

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
        topic = Topic(user_id=ko.user_id, name=name, kind=kind)
        db.add(topic)
        await db.flush()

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

    raw = await chat_completion(
        ENRICH_PROMPT.format(text=content[:4000], vocab=vocab),
        system_prompt=ENRICH_SYSTEM,
    )
    data = _parse_enrichment_json(raw)
    if not data:
        return {"enriched": False, "reason": "could not parse model output"}

    summary = data.get("summary")
    if isinstance(summary, str) and summary.strip():
        ko.summary = summary.strip()

    # Re-link topics from scratch (supports re-processing on edit).
    await db.execute(
        delete(knowledge_topics).where(knowledge_topics.c.knowledge_object_id == ko.id)
    )
    topics = _clean_labels(data.get("topics"), limit=6)
    entities = _clean_labels(data.get("entities"), limit=6)

    category_nodes = [await _attach_topic(db, ko, name, "topic") for name in topics]
    for name in entities:
        await _attach_topic(db, ko, name, "entity")

    # Assimilate this source into each category node's synthesized summary.
    for node in category_nodes:
        await reaggregate_node(db, node)

    return {"enriched": True, "topics": len(topics), "entities": len(entities)}


# ─────────────────────────────────────
# Knowledge Construction Pipeline
# ─────────────────────────────────────

async def forge_knowledge_object(
    db: AsyncSession,
    knowledge_object_id: uuid.UUID,
) -> None:
    """
    Full Forge pipeline for a knowledge object:
    1. Load the KO from DB
    2. Extract text (if file-based)
    3. Chunk the content
    4. Embed each chunk via Ollama
    5. Store chunks in document_chunks table
    6. Update KO metadata with status
    """
    from sqlalchemy import select, delete

    # Load the knowledge object
    result = await db.execute(
        select(KnowledgeObject).where(KnowledgeObject.id == knowledge_object_id)
    )
    ko = result.scalar_one_or_none()
    if ko is None:
        return

    try:
        # Get content (either from content field or from file)
        content = ko.content
        if not content and ko.source_path:
            content = extract_text_from_file(ko.source_path, ko.type)
            ko.content = content

        if not content:
            ko.metadata_ = {**ko.metadata_, "status": "failed", "error": "No content to process"}
            await db.commit()
            return

        # Chunk the text
        chunks = chunk_text(content)

        # Delete existing chunks (for re-processing on PATCH)
        await db.execute(
            delete(DocumentChunk).where(
                DocumentChunk.knowledge_object_id == knowledge_object_id
            )
        )

        # Embed and store each chunk
        for i, chunk_content in enumerate(chunks):
            embedding = await embed_text(chunk_content)
            chunk = DocumentChunk(
                knowledge_object_id=knowledge_object_id,
                chunk_text=chunk_content,
                embedding=embedding,
                chunk_index=i,
            )
            db.add(chunk)

        await db.flush()

        # V2 enrichment (summary + topics + entities). Best-effort: a failure here
        # (e.g. LLM rate-limit or no key) must NOT fail ingestion — the object is
        # still fully searchable from its embeddings.
        enrichment = {"enriched": False}
        try:
            enrichment = await enrich_knowledge_object(db, ko, content)
        except Exception as e:  # noqa: BLE001 — enrichment is intentionally non-fatal
            enrichment = {"enriched": False, "error": str(e)[:200]}

        # Update metadata with Forge output
        ko.metadata_ = {
            **ko.metadata_,
            "status": "ready",
            "chunk_count": len(chunks),
            "word_count": len(content.split()),
            "enriched": enrichment.get("enriched", False),
        }

        # Drop the raw uploaded file unless the user opted to keep it as a backup.
        # The extracted text + chunks remain, so search/chat are unaffected either way.
        keep_file = bool((ko.metadata_ or {}).get("keep_file"))
        if ko.source_path and not keep_file and os.path.exists(ko.source_path):
            try:
                os.remove(ko.source_path)
            except OSError:
                pass
            ko.source_path = None

        await db.commit()

    except Exception as e:
        ko.metadata_ = {**ko.metadata_, "status": "failed", "error": str(e)}
        await db.commit()
        raise


def save_uploaded_file(file_content: bytes, filename: str, user_id: str) -> str:
    """Save an uploaded file to the uploads directory. Returns the file path."""
    user_dir = Path(settings.UPLOAD_DIR) / str(user_id)
    user_dir.mkdir(parents=True, exist_ok=True)

    # Generate unique filename to avoid collisions
    unique_name = f"{uuid.uuid4()}_{filename}"
    file_path = user_dir / unique_name

    with open(file_path, "wb") as f:
        f.write(file_content)

    return str(file_path)
