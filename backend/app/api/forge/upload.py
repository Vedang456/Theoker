"""
Forge — Upload Routes.
File upload endpoint with Forge ingestion pipeline.

Domain: Forge (Knowledge Construction Layer)
"""
import logging
import os
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.deps import get_db, get_current_user
from app.models.user import User
from app.models.knowledge_object import KnowledgeObject
from app.models.topic import knowledge_topics
from app.schemas.knowledge import KnowledgeResponse, UploadStatusResponse
from app.services.forge.categorise import prune_or_reaggregate_nodes
from app.services.forge.extract import EXTENSION_TYPE_MAP, extract_text_from_file
from app.services.forge.pipeline import forge_knowledge_object, save_uploaded_file
from app.db.session import async_session

router = APIRouter()
logger = logging.getLogger("theoker.forge")


async def _run_forge_upload_pipeline(knowledge_object_id: UUID, file_path: str, file_type: str):
    """Run Forge text extraction + ingestion pipeline in background."""
    async with async_session() as db:
        try:
            content = extract_text_from_file(file_path, file_type)
            result = await db.execute(
                select(KnowledgeObject).where(KnowledgeObject.id == knowledge_object_id)
            )
            ko = result.scalar_one_or_none()
            if ko:
                ko.content = content
                await db.commit()

            await forge_knowledge_object(db, knowledge_object_id)
        except Exception as e:
            logger.exception("Forge upload pipeline failed for %s", knowledge_object_id)
            result = await db.execute(
                select(KnowledgeObject).where(KnowledgeObject.id == knowledge_object_id)
            )
            ko = result.scalar_one_or_none()
            if ko:
                ko.metadata_ = {**ko.metadata_, "status": "failed", "error": str(e)}
                await db.commit()


@router.post("", response_model=KnowledgeResponse, status_code=status.HTTP_201_CREATED)
async def upload_file(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str | None = Form(None),
    keep_file: bool = Form(False),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upload a file and trigger the Forge ingestion pipeline.

    keep_file=True retains the original upload as a backup (for important documents
    needed whole); otherwise the raw file is deleted after text extraction.
    """
    _, ext = os.path.splitext(file.filename or "")
    ext = ext.lower()
    file_type = EXTENSION_TYPE_MAP.get(ext)
    if not file_type:
        supported = ", ".join(sorted(EXTENSION_TYPE_MAP.keys()))
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported file type '{ext or 'unknown'}'. "
                f"Text-based files are supported: {supported}. "
                "Images, audio, and video are planned for a later milestone."
            ),
        )

    file_content = await file.read()
    file_path = save_uploaded_file(file_content, file.filename or "unnamed", str(current_user.id))

    ko = KnowledgeObject(
        user_id=current_user.id,
        title=title or file.filename or "Untitled Upload",
        type=file_type,
        source_path=file_path,
        metadata_={
            "status": "processing",
            "original_filename": file.filename,
            "keep_file": keep_file,
        },
    )
    db.add(ko)
    await db.flush()
    await db.refresh(ko)

    background_tasks.add_task(_run_forge_upload_pipeline, ko.id, file_path, file_type)

    return KnowledgeResponse(
        id=ko.id,
        user_id=ko.user_id,
        title=ko.title,
        type=ko.type,
        content=None,
        summary=ko.summary,
        source_path=ko.source_path,
        metadata_=ko.metadata_,
        created_at=ko.created_at,
        updated_at=ko.updated_at,
        status="processing",
    )


@router.get("/{upload_id}", response_model=UploadStatusResponse)
async def get_upload_status(
    upload_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Check the Forge ingestion status of an uploaded file."""
    result = await db.execute(
        select(KnowledgeObject).where(
            KnowledgeObject.id == upload_id,
            KnowledgeObject.user_id == current_user.id,
        )
    )
    ko = result.scalar_one_or_none()
    if not ko:
        raise HTTPException(status_code=404, detail="Upload not found")

    return UploadStatusResponse(
        id=ko.id,
        title=ko.title,
        type=ko.type,
        status=ko.metadata_.get("status", "ready") if ko.metadata_ else "ready",
        created_at=ko.created_at,
    )


@router.delete("/{upload_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_upload(
    upload_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete an uploaded file and its knowledge object."""
    result = await db.execute(
        select(KnowledgeObject).where(
            KnowledgeObject.id == upload_id,
            KnowledgeObject.user_id == current_user.id,
        )
    )
    ko = result.scalar_one_or_none()
    if not ko:
        raise HTTPException(status_code=404, detail="Upload not found")

    # Topics this source contributed to (captured before deletion) so we can maintain
    # the category nodes exactly as DELETE /knowledge does — re-summarize survivors,
    # prune nodes left with zero sources. Without this, deleting via the upload route
    # would leave orphaned/stale category nodes.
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

    if ko.source_path and os.path.exists(ko.source_path):
        os.remove(ko.source_path)

    await db.delete(ko)  # cascades chunks + knowledge_topics links
    await db.flush()
    await prune_or_reaggregate_nodes(db, topic_ids)
