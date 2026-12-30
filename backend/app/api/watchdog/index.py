"""The vector map build: status, start, stop."""
from fastapi import APIRouter, Depends

from app.core.config import settings
from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.watchdog import IndexRequest
from app.watchdog import indexer
from app.watchdog.errors import WatchdogError

router = APIRouter(prefix="/index")


@router.get("")
async def index_status(include_code: bool = False, fresh: bool = False, user: User = Depends(get_current_user)):
    return await indexer.status(user.id, include_code, fresh)


@router.post("", status_code=202)
async def index_start(req: IndexRequest, user: User = Depends(get_current_user)):
    """Build or update the vector map. Only ever started by you."""
    if not settings.watch_folders:
        raise WatchdogError(400, "No folders are watched. Set WATCH_FOLDERS in .env and restart.")
    if not indexer.start(user.id, req.include_code):
        raise WatchdogError(409, "The vector map is already being updated")
    return {"started": True}


@router.post("/stop", status_code=202)
async def index_stop():
    indexer.progress.stop = True
    return {"stopping": True}
