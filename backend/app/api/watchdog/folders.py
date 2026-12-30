"""Which folders are read."""
from fastapi import APIRouter

from app.schemas.watchdog import FoldersRequest
from app.watchdog import folders

router = APIRouter(prefix="/folders")


@router.get("")
async def get_folders():
    return folders.current()


@router.put("")
async def set_folders(req: FoldersRequest):
    """Choose what Watchdog may list, and what is never sent."""
    return folders.save(req.watch, req.never_send)
