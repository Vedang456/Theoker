"""List, suggest, preview, load and release."""
from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.nexus.knowledge import _run_forge_pipeline
from app.core.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.watchdog import FileRequest, LoadRequest, SuggestRequest
from app.watchdog import listing, loading

router = APIRouter()


async def list_files(q: str = "", user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """The catalog. Reads metadata only; no file is opened."""
    return await listing.list_files(db, user.id, q)


@router.post("/suggest")
async def suggest(req: SuggestRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Files on this computer that match a question and are not loaded."""
    return await loading.suggest(db, user.id, req.question)


@router.post("/preview")
async def preview(req: FileRequest):
    """What loading this file would send."""
    return loading.preview(req.path)


@router.post("/load", status_code=202)
async def load_file(
    req: LoadRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Copy a file's text into Theoker and index it. Needs `approved`."""
    knowledge_id = await loading.load(db, user.id, req.path, req.approved)
    background_tasks.add_task(_run_forge_pipeline, knowledge_id)
    return {"knowledge_id": str(knowledge_id), "status": "processing"}


@router.post("/release", status_code=204)
async def release(req: FileRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Remove Theoker's copy. The file on disk is not touched."""
    await loading.release(db, user.id, req.path)
