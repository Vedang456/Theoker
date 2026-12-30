"""
Watchdog routes, all under /watchdog and only for the local user. The logic is in app/watchdog/.
"""
from fastapi import APIRouter, Depends

from app.api.watchdog import files, folders, index, moves
from app.core.deps import require_local

router = APIRouter(dependencies=[Depends(require_local)])
# The list is at /watchdog itself, so it is added without a sub-path.
router.add_api_route("", files.list_files, methods=["GET"])
for part in (files, folders, index, moves):
    router.include_router(part.router)
