"""Orion — Vector map route. The logic is in services/vector_map.py."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, get_db
from app.models.user import User
from app.services.vector_map import VectorMap, build_map

router = APIRouter()


@router.get("/map", response_model=VectorMap)
async def vector_map(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """The current user's files, placed for drawing."""
    return await build_map(db, current_user.id)
