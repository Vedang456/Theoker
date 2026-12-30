"""Move and rename files and folders."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.watchdog import MoveRequest, RenameRequest
from app.watchdog import relocate

router = APIRouter()


@router.get("/move-options")
async def move_options(path: str):
    """The file and the folders above it that could be moved, with any warning."""
    return relocate.options(path)


@router.post("/move")
async def move_entry(req: MoveRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Move a file in Theoker, or a folder holding some, to another folder."""
    return await relocate.move(db, user.id, req.path, req.folder)


@router.post("/rename")
async def rename_entry(req: RenameRequest, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Rename a file in Theoker, or a folder holding some."""
    return await relocate.rename(db, user.id, req.path, req.name)
