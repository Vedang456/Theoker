"""Forge: ingestion from a source to stored, embedded chunks."""
import logging
import os
import uuid
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.core import flow
from app.core.config import settings
from app.models.knowledge_object import KnowledgeObject
from app.models.document_chunk import DocumentChunk
from app.services.embeddings import embed_texts
from app.services.forge.categorise import enrich_knowledge_object
from app.services.forge.chunk import chunk_text
from app.services.forge.extract import extract_text_from_file
from app.vision.core import Blocked
from app.watchdog.service import may_send

logger = logging.getLogger("theoker.forge")


async def forge_knowledge_object(
    db: AsyncSession,
    knowledge_object_id: uuid.UUID,
) -> None:
    """
    Full Forge pipeline for a knowledge object:
    1. Load the KO from DB
    2. Extract text (if file-based)
    3. Chunk the content
    4. Embed the chunks (OpenAI)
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

        if not may_send(ko.metadata_):
            raise Blocked("This file's folder is marked never send")

        # Chunk the text
        chunks = chunk_text(content)
        flow.record("forge", "Split a source", f"{ko.title}: {len(chunks)} chunk(s)", source=(ko.metadata_ or {}).get("origin", "uploads"))

        # Embed before touching stored chunks, so a provider failure leaves them intact.
        embeddings = await embed_texts(chunks)

        # Delete existing chunks (for re-processing on PATCH)
        await db.execute(
            delete(DocumentChunk).where(
                DocumentChunk.knowledge_object_id == knowledge_object_id
            )
        )

        for i, (chunk_content, embedding) in enumerate(zip(chunks, embeddings)):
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
            # In a savepoint, so a failure here cannot undo the stored chunks.
            async with db.begin_nested():
                enrichment = await enrich_knowledge_object(db, ko, content)
        except Exception as e:  # noqa: BLE001 — enrichment is intentionally non-fatal
            logger.exception("Enrichment failed for %s", knowledge_object_id)
            enrichment = {"enriched": False, "error": (str(e) or type(e).__name__)[:200]}
        else:
            if not enrichment["enriched"]:
                logger.warning(
                    "Enrichment failed for %s: %s", knowledge_object_id, enrichment.get("reason")
                )

        # Update metadata with Forge output
        # Errors from an earlier run are dropped so they don't outlive a successful retry.
        metadata = {k: v for k, v in ko.metadata_.items() if k not in ("error", "enrichment_error")}
        metadata.update(
            status="ready",
            chunk_count=len(chunks),
            word_count=len(content.split()),
            enriched=enrichment["enriched"],
        )
        if not enrichment["enriched"]:
            metadata["enrichment_error"] = enrichment.get("error") or enrichment.get("reason")
        ko.metadata_ = metadata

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
        flow.record("store", "Stored", f"{ko.title}: {len(chunks)} vector(s)", source="openai")

    except Exception as e:
        # A failed database write leaves the session unusable until it is rolled back.
        await db.rollback()
        ko = await db.get(KnowledgeObject, knowledge_object_id)
        if ko:
            ko.metadata_ = {**ko.metadata_, "status": "failed", "error": str(e)[:500]}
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
